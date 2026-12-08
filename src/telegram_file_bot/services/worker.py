from multiprocessing import Process, Value
from docling.document_converter import DocumentConverter
from docling.datamodel.base_models import DocumentStream
from docling.chunking import HybridChunker
from  docling.exceptions import ConversionError
from io import BytesIO
import asyncio
from aiogram.types import Document
from sqlalchemy.ext.asyncio import AsyncSession
from telegram_file_bot.db.models import File, Chunk, User
from telegram_file_bot.services.storage import FileService
from telegram_file_bot.services.rag import RAG
from telegram_file_bot.db.database import session_factory
from sqlalchemy import select
from fastapi import UploadFile


from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
from docling.datamodel.accelerator_options import AcceleratorOptions, AcceleratorDevice
from docling.document_converter import DocumentConverter, PdfFormatOption



TEXT_EXTENSIONS = {
    "txt",
    "md",
    "py",
    "js",
    "ts",
    "json",
    "yaml",
    "yml",
    "csv",
    "html",
    "css",
    "sql",
    "sh",
    "log",
    "xml",
    "toml",
    "ini",
}

TEXT_MIME_TYPES = {
    "text/plain",
    "text/markdown",
    "text/x-markdown",
    "text/x-python",
    "application/x-python-code",
    "text/x-script.python",
    "text/javascript",
    "application/javascript",
    "text/typescript",
    "application/typescript",
    "application/x-typescript",
    "application/json",
    "text/json",
    "application/yaml",
    "text/yaml",
    "text/x-yaml",
    "application/x-yaml",
    "text/csv",
    "application/csv",
    "text/html",
    "text/css",
    "application/sql",
    "text/x-sql",
    "text/sql",
    "application/x-sh",
    "text/x-shellscript",
    "application/x-shellscript",
    "text/x-log",
    "application/xml",
    "text/xml",
    "application/toml",
    "text/x-toml",
    "text/x-ini",
}

class TextChunk:
    def __init__(self,text:str):
        self.text = text



class Worker:

    chunker = HybridChunker()
    file_service = FileService()
    rag = RAG()

    def __init__(self):
        opts = PdfPipelineOptions()
        opts.do_ocr = False                                      
        opts.table_structure_options.mode = TableFormerMode.FAST 
        opts.accelerator_options = AcceleratorOptions(num_threads=8, device=AcceleratorDevice.CPU)
        self.converter = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
        )
        self.converter.initialize_pipeline(InputFormat.PDF)  

    def chunk_text(self, text: str, chunk_size: int = 2000, overlap: int = 200) -> list[TextChunk]:
        chunks = []
        for start in range(0, len(text), chunk_size):
            if start > 0:
                start = start - overlap
            end = start + chunk_size
            if end > len(text):
                chunk = TextChunk(text[start:len(text)])
            chunk = TextChunk(text[start:end])
            chunks.append(chunk)
        return chunks


        
    

    async def chunking(self, file_name:str, mime_type: str, file_obj: BytesIO):
        '''return iterable object which contains chunks'''
        file_obj.seek(0)
        ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
        if ext in TEXT_EXTENSIONS and mime_type in TEXT_MIME_TYPES:
            text = await asyncio.to_thread(file_obj.read)
            text = text.decode("utf-8", errors="replace")
            chunks = await asyncio.to_thread(self.chunk_text, text=text)
            return chunks
        
        try:
            doc = DocumentStream(name = file_name, stream = file_obj)
            converted_doc = await asyncio.to_thread(self.converter.convert, doc)
        except ConversionError:
            return None
        else:
            return await asyncio.to_thread(
                lambda: list(self.chunker.chunk(dl_doc=converted_doc.document))
            )

    
    async def upload_file_to_db(self, user_id: int, doc: Document, file_obj: BytesIO):
        with BytesIO(file_obj.getvalue()) as upload_stream:
            name = await self.file_service.upload_file(upload_stream)
        
        file = File(file_type = doc.mime_type,
                    size = doc.file_size,
                    name=doc.file_name,
                    remote_storage_url = name,
                    user_id = user_id
                    )
        
        async with session_factory.begin() as session:
            
            user = await session.get(User, user_id)
            user.storage_used = user.storage_used + doc.file_size
            session.add(file)
            await session.flush()
            chunks = await self.chunking(doc.file_name, doc.mime_type, file_obj)
            if not chunks:
                return 
            vectors = await self.rag.vectorize(chunks)

            for v in vectors:
                chunk = Chunk(
                    chunk_content = v["chunk_content"],
                    vector = v["vector"],
                    file_id = file.id 
                )
                session.add(chunk)
                await session.flush()
            await session.commit()

    async def upload_file_app(self, user_id: int, file: UploadFile):
        data = await file.read()
        with BytesIO(data) as upload_stream:
            name = await self.file_service.upload_file(upload_stream)

        file_obj = File(
            file_type=file.content_type,
            size=len(data),
            name=file.filename,
            remote_storage_url=name,
            user_id=user_id,
        )

        async with session_factory.begin() as session:
            user = await session.get(User, user_id)
            user.storage_used = user.storage_used + len(data)
            session.add(file_obj)
            await session.flush()

            with BytesIO(data) as chunk_stream:
                chunks = await self.chunking(
                    file.filename, file.content_type, chunk_stream
                )
            if not chunks:
                return
            vectors = await self.rag.vectorize(chunks)

            for v in vectors:
                chunk = Chunk(
                    chunk_content=v["chunk_content"],
                    vector=v["vector"],
                    file_id=file_obj.id,
                )
                session.add(chunk)
                await session.flush()
            await session.commit()



worker = Worker()
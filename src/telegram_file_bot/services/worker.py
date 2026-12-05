from multiprocessing import Process, Value
from docling.document_converter import DocumentConverter
from docling.datamodel.base_models import DocumentStream
from docling.chunking import HybridChunker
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


class Worker:

    converter = DocumentConverter()
    chunker = HybridChunker()
    file_service = FileService()
    rag = RAG()
    

    def chunking(self, file_name:str, file_obj: BytesIO):
        '''return iterable object which contains chunks'''
        file_obj.seek(0)
        doc = DocumentStream(name = file_name, stream = file_obj)
        converted_doc = self.converter.convert(doc)
        chunks = list(self.chunker.chunk(dl_doc=converted_doc.document))

        return chunks
    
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
            vectors = self.rag.vectorize(self.chunking(doc.file_name, file_obj))
            for v in vectors:
                chunk = Chunk(
                    chunk_content = v["chunk_content"],
                    vector = v["vector"][0],
                    file_id = file.id 
                )
                session.add(chunk)
                await session.flush()
            await session.commit()

    async def upload_file_app(self, user_id: int, file: UploadFile):
            
            name = await self.file_service.upload_file(file.file)
            file = File(file_type = file.content_type,
                        size = file.size,
                        name=file.filename,
                        remote_storage_url = name,
                        user_id = user_id
                        )
            
            async with session_factory.begin() as session:
                
                user = await session.get(User, user_id)
                user.storage_used = user.storage_used + file.size
                session.add(file)
                await session.flush()
                vectors = self.rag.vectorize(self.chunking(file.filename, file.file))
                for v in vectors:
                    chunk = Chunk(
                        chunk_content = v["chunk_content"],
                        vector = v["vector"][0],
                        file_id = file.id 
                    )
                    session.add(chunk)
                    await session.flush()
                await session.commit()



worker = Worker()
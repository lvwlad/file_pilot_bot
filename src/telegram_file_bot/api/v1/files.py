from fastapi import APIRouter, Body, Depends, UploadFile, Path, HTTPException
from fastapi.responses import StreamingResponse
from telegram_file_bot.db.database import get_session
from sqlalchemy.ext.asyncio import AsyncSession
from telegram_file_bot.db.models import User, File
from sqlalchemy import select
from telegram_file_bot.api.v1.schemas import Files
from telegram_file_bot.services.worker import worker

router = APIRouter(prefix="/api/v1")


@router.post(path="/files", response_model=list[Files])
async def get_files(user_id: int = Body(), session: AsyncSession = Depends(get_session)):
    query = select(File).where(File.user_id == user_id)
    response = await session.execute(query)
    files: list[File] = response.scalars().all()
    return files


@router.post(path="/files/upload")
async def upload_file(file: UploadFile, user_id: int = Body()):
    await worker.upload_file_app(user_id, file)
    return {"message": "file was stored"}

@router.post(path="/files/search")
async def search(user_id: int = Body(), query: str = Body(), session: AsyncSession = Depends(get_session)):
    result = await worker.rag.search(session, query, user_id)
    return result

@router.get(path="/files/{s3_name}")
async def get_downloaded_link(s3_name: str = Path(), session: AsyncSession = Depends(get_session)):
    file = await session.scalar(select(File).where(File.remote_storage_url == s3_name))
    if file is None:
        raise HTTPException(status_code=404, detail="File not found")
    return worker.file_service.generate_url(s3_name, file.name)









    


    
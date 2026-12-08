import os
import io
import uuid

import asyncio
import boto3
from botocore.client import Config
from dotenv import load_dotenv
from urllib.parse import quote

load_dotenv()

class FileService:

    def __init__(self):

        self.s3_client = boto3.client(
            service_name='s3',
            endpoint_url='https://storage.yandexcloud.net',
            region_name='ru-central1',
            aws_access_key_id=os.getenv("CLOUD_STORAGE_KEY_ID"),
            aws_secret_access_key=os.getenv("CLOUD_STORAGE_KEY"),
            config=Config(signature_version='s3v4'),
        )
        self.bucket_name = os.getenv("BUCKET_NAME")

        
    async def upload_file(self, buffer: io.BytesIO ):

        unique_name = str(uuid.uuid4())
        await asyncio.to_thread(self.s3_client.upload_fileobj,
                                buffer,
                                self.bucket_name,
                                unique_name
        )
        return unique_name
    
    def generate_url(self, file_key: str, filename: str):
        params = {
            "Bucket": self.bucket_name, 
            "Key": file_key,
            "ResponseContentDisposition": (
            f"attachment; filename=\"file\"; filename*=UTF-8''{quote(filename)}"
        ),

        }

        url = self.s3_client.generate_presigned_url(
            'get_object',
            Params=params,
            ExpiresIn=3600,   # срок действия в секундах
            
        ) 
        return url


async def _main():
    fs = FileService()
    buffer = io.BytesIO(b"hello s3")
    await fs.upload_file(buffer)
    print(fs.generate_url("c28d141d-fea5-418c-b0da-eaadb9a979e9"))

if __name__ == "__main__":
    asyncio.run(main=_main())
    

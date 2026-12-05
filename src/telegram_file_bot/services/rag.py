import asyncio
from ollama import embed, Client
from os import getenv
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from telegram_file_bot.db.models import Chunk, File


class RAG:
    def __init__(self):
        self.model = getenv("EMBED_MODEL")
        self.client = Client(getenv("OLLAMA_URL"))


    def vectorize(self, chunks):
        '''Agrs:
            chunks: iterable object
        '''
        vectors = []
        for c in chunks:
            response = self.client.embed(model = self.model, input = c.text)
            v = {"chunk_content": c.text,
                 "vector": response.embeddings
                 }
            vectors.append(v)
        return vectors

    async def search(
        self,
        session: AsyncSession,
        query: str,
        user_id: int,
        limit: int = 5,
    ):
        response = await asyncio.to_thread(
            self.client.embed,
            model=self.model,
            input=query,
        )
        query_vector = response.embeddings[0]
        distance = Chunk.vector.cosine_distance(query_vector)

        stmt = (
            select(
                Chunk.chunk_content,
                File.name.label("file_name"),
                (1 - distance).label("similarity"),
            )
            .join(File, File.id == Chunk.file_id)
            .where(File.user_id == user_id)
            .order_by(distance)
            .limit(limit)
        )

        result = await session.execute(stmt)
        return [dict(row) for row in result.mappings()]
        




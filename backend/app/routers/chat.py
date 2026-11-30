"""Chat routes — ask questions and get streamed answers with citations."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.database import get_db
from app.middleware.auth import get_current_user
from app.middleware.rate_limit import limiter
from app.models.chat import Chat, ChatMessage
from app.models.document import Document
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse, ChatListResponse
from app.services.rag import query_documents

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])


@router.post("/chat")
@limiter.limit("30/minute")
async def chat(
    request: Request,
    body: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Ask a question. Returns an SSE stream with citations and the answer.

    Event types:
    - `citations`: JSON array of citation objects
    - `token`: individual answer text chunks
    - `done`: signals the stream is complete, includes message_id
    """
    # Validate document_ids belong to the user
    if body.document_ids:
        result = await db.execute(
            select(Document.id).where(
                Document.id.in_(body.document_ids),
                Document.user_id == user.id,
            )
        )
        valid_ids = {row[0] for row in result.fetchall()}
        invalid = set(body.document_ids) - valid_ids
        if invalid:
            raise HTTPException(status_code=400, detail=f"Documents not found: {', '.join(invalid)}")

    # Get or create chat
    chat_obj: Chat
    if body.chat_id:
        result = await db.execute(
            select(Chat).where(Chat.id == body.chat_id, Chat.user_id == user.id)
        )
        chat_obj_result = result.scalar_one_or_none()
        if not chat_obj_result:
            raise HTTPException(status_code=404, detail="Chat not found")
        chat_obj = chat_obj_result
    else:
        # Create new chat with the question as title
        title = body.question[:80] + ("..." if len(body.question) > 80 else "")
        chat_obj = Chat(user_id=user.id, title=title)
        db.add(chat_obj)
        await db.commit()
        await db.refresh(chat_obj)

    # Save user message
    user_msg = ChatMessage(
        chat_id=chat_obj.id,
        role="user",
        content=body.question,
    )
    db.add(user_msg)
    await db.commit()

    # We need the chat_id and user_id for the streaming generator
    chat_id = chat_obj.id
    user_id = user.id
    question = body.question
    document_ids = body.document_ids

    async def event_generator():
        answer_parts: list[str] = []
        citations_data = None

        try:
            async for chunk in query_documents(
                user_id=user_id,
                question=question,
                document_ids=document_ids,
            ):
                if chunk.startswith("CITATIONS:"):
                    citations_json = chunk[len("CITATIONS:"):]
                    citations_data = json.loads(citations_json)
                    yield {"event": "citations", "data": citations_json}
                else:
                    answer_parts.append(chunk)
                    yield {"event": "token", "data": json.dumps({"text": chunk})}

            # Save assistant message to DB
            full_answer = "".join(answer_parts)
            async with db.begin():
                assistant_msg = ChatMessage(
                    chat_id=chat_id,
                    role="assistant",
                    content=full_answer,
                    citations=citations_data,
                )
                db.add(assistant_msg)

            yield {
                "event": "done",
                "data": json.dumps({
                    "chat_id": chat_id,
                    "message_id": assistant_msg.id,
                }),
            }

        except Exception as exc:
            logger.exception("Chat streaming error")
            yield {
                "event": "error",
                "data": json.dumps({"detail": "An error occurred while generating the answer."}),
            }

    return EventSourceResponse(event_generator())


@router.get("/chats", response_model=ChatListResponse)
async def list_chats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all chats for the current user, most recent first."""
    result = await db.execute(
        select(Chat)
        .where(Chat.user_id == user.id)
        .order_by(Chat.updated_at.desc())
    )
    chats = list(result.scalars().all())
    return ChatListResponse(chats=chats, total=len(chats))


@router.get("/chats/{chat_id}", response_model=ChatResponse)
async def get_chat(
    chat_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a chat and all its messages."""
    result = await db.execute(
        select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id)
    )
    chat_obj = result.scalar_one_or_none()
    if not chat_obj:
        raise HTTPException(status_code=404, detail="Chat not found")

    # Eagerly load messages
    msg_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.chat_id == chat_id)
        .order_by(ChatMessage.created_at)
    )
    messages = list(msg_result.scalars().all())
    chat_obj.messages = messages

    return chat_obj

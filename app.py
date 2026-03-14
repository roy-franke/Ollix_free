import chainlit as cl

from core.database import init_db, seed_demo_data
from auth.services import authenticate
from courses.services import get_accessible_courses
from ai.services import (
    get_course_assistants,
    start_course_chat,
    add_message_to_chat,
)

init_db()
seed_demo_data()


@cl.password_auth_callback
def auth_callback(username: str, password: str):
    user = authenticate(username, password)
    if user is None:
        return None
    return cl.User(
        identifier=user["username"],
        metadata={"user_id": user["id"], "role": user["role"], "display_name": user["display_name"]},
    )


@cl.on_chat_start
async def on_chat_start():
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata["role"]

    courses = get_accessible_courses(user_id)

    if not courses:
        await cl.Message(content="You are not enrolled in any courses yet. Contact a teacher to get started.").send()
        return

    actions = [
        cl.Action(
            name="select_course",
            payload={"course_id": c["id"]},
            label=c["title"],
            description=c["description"][:80] if c["description"] else "",
        )
        for c in courses
    ]

    await cl.Message(
        content=f"Welcome, **{cl_user.metadata['display_name']}** ({role})!\n\nSelect a course to begin:",
        actions=actions,
    ).send()


@cl.action_callback("select_course")
async def on_select_course(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    course_id = action.payload["course_id"]

    assistants = get_course_assistants(course_id, user_id)

    if not assistants:
        await cl.Message(content="This course has no assistants configured yet.").send()
        cl.user_session.set("course_id", course_id)
        cl.user_session.set("chat_record", None)
        return

    if len(assistants) == 1:
        assistant = assistants[0]
        chat_record = start_course_chat(course_id, user_id, assistant["id"], f"Chat - {assistant['name']}")
        cl.user_session.set("course_id", course_id)
        cl.user_session.set("chat_record", chat_record)
        cl.user_session.set("assistant_record", assistant)
        await cl.Message(content=f"You're now in **{action.label}** with assistant **{assistant['name']}**. Ask anything!").send()
        return

    assistant_actions = [
        cl.Action(
            name="select_assistant",
            payload={"course_id": course_id, "assistant_id": a["id"]},
            label=a["name"],
        )
        for a in assistants
    ]
    cl.user_session.set("course_id", course_id)
    await cl.Message(content=f"**{action.label}** — Choose an assistant:", actions=assistant_actions).send()


@cl.action_callback("select_assistant")
async def on_select_assistant(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    course_id = action.payload["course_id"]
    assistant_id = action.payload["assistant_id"]

    from ai.models import get_assistant
    assistant = get_assistant(assistant_id)

    chat_record = start_course_chat(course_id, user_id, assistant_id, f"Chat - {assistant['name']}")
    cl.user_session.set("course_id", course_id)
    cl.user_session.set("chat_record", chat_record)
    cl.user_session.set("assistant_record", assistant)

    await cl.Message(content=f"Now chatting with **{assistant['name']}**. Ask anything!").send()


@cl.on_message
async def on_message(message: cl.Message):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    course_id = cl.user_session.get("course_id")
    chat_record = cl.user_session.get("chat_record")

    if not course_id:
        await cl.Message(content="Please select a course first. Type `/start` or refresh to see your courses.").send()
        return

    if not chat_record:
        await cl.Message(content="No assistant is available in this course yet. A teacher needs to create one.").send()
        return

    add_message_to_chat(chat_record["id"], user_id, "user", message.content)

    assistant_record = cl.user_session.get("assistant_record")
    instructions = assistant_record["instructions"] if assistant_record else ""

    response_text = (
        f"[Phase 1 placeholder — no LLM connected yet]\n\n"
        f"**Course:** {course_id[:8]}…\n"
        f"**Assistant:** {assistant_record['name'] if assistant_record else 'N/A'}\n"
        f"**Your message:** {message.content}\n\n"
        f"_Connect an LLM in Phase 2 to get real responses._"
    )

    add_message_to_chat(chat_record["id"], user_id, "assistant", response_text)

    await cl.Message(content=response_text).send()

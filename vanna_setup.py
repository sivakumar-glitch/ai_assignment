import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from vanna import Agent, AgentConfig
from vanna.core.registry import ToolRegistry
from vanna.core.user import RequestContext, User, UserResolver
from vanna.integrations.local.agent_memory import DemoAgentMemory
from vanna.integrations.sqlite import SqliteRunner
from vanna.tools import RunSqlTool, VisualizeDataTool
from vanna.tools.agent_memory import SaveQuestionToolArgsTool, SearchSavedCorrectToolUsesTool

DB_PATH = Path("clinic.db")
DEFAULT_ACCESS_GROUP = "users"
DEFAULT_USER_ID = "default-user"
DEFAULT_EMAIL = "default.user@example.com"


@dataclass
class AppConfig:
    llm_provider: str
    model: str
    database_path: str


class DefaultUserResolver(UserResolver):
    async def resolve_user(self, request_context: RequestContext) -> User:
        return User(
            id=DEFAULT_USER_ID,
            email=DEFAULT_EMAIL,
            group_memberships=[DEFAULT_ACCESS_GROUP],
            metadata={"source": "default-resolver"},
        )


def get_llm_service():
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

    if provider == "gemini":
        from vanna.integrations.google import GeminiLlmService

        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY is required when LLM_PROVIDER=gemini")

        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        return GeminiLlmService(model=model, api_key=api_key), AppConfig(provider, model, str(DB_PATH))

    if provider == "groq":
        from vanna.integrations.openai import OpenAILlmService

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY is required when LLM_PROVIDER=groq")

        model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
        return (
            OpenAILlmService(
                model=model,
                api_key=api_key,
                base_url="https://api.groq.com/openai/v1",
            ),
            AppConfig(provider, model, str(DB_PATH)),
        )

    if provider == "ollama":
        from vanna.integrations.openai import OpenAILlmService

        model = os.getenv("OLLAMA_MODEL", "llama3")
        return (
            OpenAILlmService(
                model=model,
                api_key="ollama",
                base_url="http://localhost:11434/v1",
            ),
            AppConfig(provider, model, str(DB_PATH)),
        )

    raise ValueError("Unsupported LLM_PROVIDER. Choose one of: gemini, groq, ollama")


def create_tool_registry(sqlite_runner: SqliteRunner) -> ToolRegistry:
    tools = ToolRegistry()

    tools.register_local_tool(
        RunSqlTool(sql_runner=sqlite_runner),
        access_groups=[DEFAULT_ACCESS_GROUP],
    )
    tools.register_local_tool(
        VisualizeDataTool(),
        access_groups=[DEFAULT_ACCESS_GROUP],
    )
    tools.register_local_tool(
        SaveQuestionToolArgsTool(),
        access_groups=[DEFAULT_ACCESS_GROUP],
    )
    tools.register_local_tool(
        SearchSavedCorrectToolUsesTool(),
        access_groups=[DEFAULT_ACCESS_GROUP],
    )

    return tools


def create_agent(memory: Optional[DemoAgentMemory] = None):
    load_dotenv(override=True)

    if not DB_PATH.exists():
        raise FileNotFoundError(
            "clinic.db not found. Run `python setup_database.py` before starting the server."
        )

    llm_service, app_config = get_llm_service()
    sqlite_runner = SqliteRunner(database_path=str(DB_PATH))
    tools = create_tool_registry(sqlite_runner=sqlite_runner)
    agent_memory = memory or DemoAgentMemory(max_items=2000)

    agent = Agent(
        llm_service=llm_service,
        tool_registry=tools,
        user_resolver=DefaultUserResolver(),
        agent_memory=agent_memory,
        config=AgentConfig(),
    )

    return agent, app_config

import os

from dotenv import load_dotenv

load_dotenv()

from backend.services.judge0_execution_service import judge0_execution_service
from backend.services.paiza_execution_service import paiza_execution_service


def get_code_execution_service():
    provider = (
        os.getenv("CODE_EXECUTOR_PROVIDER")
        or os.getenv("CODE_RUNNER_PROVIDER")
        or "judge0"
    ).strip().lower()
    if provider in {"paiza", "paiza.io", "rapidapi-paiza"}:
        return paiza_execution_service
    return judge0_execution_service


code_execution_service = get_code_execution_service()

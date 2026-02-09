import logging
import os

from django.apps import AppConfig


class CrmIaAppConfig(AppConfig):
    name = "crm_ia_app"

    def ready(self) -> None:
        logger = logging.getLogger(__name__)
        api_key = os.environ.get("LANGSMITH_API_KEY")
        tracing = os.environ.get("LANGCHAIN_TRACING_V2")
        project = os.environ.get("LANGCHAIN_PROJECT")
        if api_key:
            if str(tracing).lower() not in {"true", "1", "yes", "on"}:
                logger.warning("langsmith.disabled tracing_v2=%s project=%s", tracing, project)
            else:
                logger.info("langsmith.enabled project=%s", project)

from sqlalchemy.engine import Connection, Engine

from relink.integrations.openai_embeddings import (
    OpenAICompatibleEmbeddingProvider,
)
from relink.kernel.services import CognitiveKernel
from relink.plugins.host import PluginHost
from relink.plugins.protocol import PackContext
from relink.plugins.registry import EntryPointPackRegistry
from relink.settings import EmbeddingConfig
from relink.storage.repositories import (
    SqlAlchemyKernelRepository,
    SqlAlchemyPackInstallationRepository,
)


def create_cognitive_kernel(
    *,
    engine: Engine | Connection,
    embedding_config: EmbeddingConfig | None,
) -> CognitiveKernel:
    repository = SqlAlchemyKernelRepository(engine)
    return CognitiveKernel(
        objects=repository,
        search=repository,
        relations=repository,
        analyses=repository,
        goals=repository,
        tasks=repository,
        actions=repository,
        schedules=repository,
        embeddings=(
            None
            if embedding_config is None
            else OpenAICompatibleEmbeddingProvider(
                base_url=embedding_config.base_url,
                api_key=embedding_config.api_key,
                model=embedding_config.model,
            )
        ),
    )


def create_plugin_host(
    *,
    engine: Engine | Connection,
    kernel: CognitiveKernel,
) -> PluginHost:
    return PluginHost(
        registry=EntryPointPackRegistry(),
        installations=SqlAlchemyPackInstallationRepository(engine),
        context=PackContext(kernel=kernel),
    )

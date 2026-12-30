"""Catálogo curado de fuentes de casos de uso de IA (YouTube RSS, Global y Perú/Latam)."""

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class AISource:
    id: str
    name: str
    kind: str  # "youtube" | "blog" | "news"
    scope: str  # "global" | "peru_latam"
    language: str  # "es" | "en"
    feed_url: str
    site_url: str
    default_profile: str  # "negocio" | "tecnico" | "mixto"


CURATED_SOURCES: List[AISource] = [
    # YouTube (RSS nativo de canales — sin API key)
    AISource(
        id="yt_googlecloud",
        name="Google Cloud Tech",
        kind="youtube",
        scope="global",
        language="en",
        feed_url="https://www.youtube.com/feeds/videos.xml?channel_id=UCJS9pqu9BzkAMNTmzNMNhvg",
        site_url="https://www.youtube.com/@GoogleCloudTech",
        default_profile="mixto",
    ),
    AISource(
        id="yt_openai",
        name="OpenAI (YouTube)",
        kind="youtube",
        scope="global",
        language="en",
        feed_url="https://www.youtube.com/feeds/videos.xml?channel_id=UCXZCJLdBC09xxGZ6gcdrc6A",
        site_url="https://www.youtube.com/@OpenAI",
        default_profile="mixto",
    ),
    AISource(
        id="yt_deeplearning",
        name="DeepLearning.AI",
        kind="youtube",
        scope="global",
        language="en",
        feed_url="https://www.youtube.com/feeds/videos.xml?channel_id=UCcIXc5mJsHVYTZR1maL5l9w",
        site_url="https://www.youtube.com/@Deeplearningai",
        default_profile="tecnico",
    ),
    AISource(
        id="yt_dotcsv",
        name="Dot CSV",
        kind="youtube",
        scope="global",
        language="es",
        feed_url="https://www.youtube.com/feeds/videos.xml?channel_id=UCy5znSnfMsDwaLlROnZ7Qbg",
        site_url="https://www.youtube.com/@DotCSV",
        default_profile="mixto",
    ),
    AISource(
        id="yt_networkchuck",
        name="NetworkChuck",
        kind="youtube",
        scope="global",
        language="en",
        feed_url="https://www.youtube.com/feeds/videos.xml?channel_id=UC9x0AN7BWHpCDHSm9NiJFJQ",
        site_url="https://www.youtube.com/@NetworkChuck",
        default_profile="tecnico",
    ),
    # Blogs técnicos y casos de empresas globales
    AISource(
        id="google_ai_blog",
        name="Google AI Blog",
        kind="blog",
        scope="global",
        language="en",
        feed_url="https://blog.google/technology/ai/rss/",
        site_url="https://blog.google/technology/ai/",
        default_profile="mixto",
    ),
    AISource(
        id="openai_blog",
        name="OpenAI News",
        kind="blog",
        scope="global",
        language="en",
        feed_url="https://openai.com/news/rss.xml",
        site_url="https://openai.com/news/",
        default_profile="mixto",
    ),
    AISource(
        id="huggingface_blog",
        name="Hugging Face Blog",
        kind="blog",
        scope="global",
        language="en",
        feed_url="https://huggingface.co/blog/feed.xml",
        site_url="https://huggingface.co/blog",
        default_profile="tecnico",
    ),
    AISource(
        id="aws_ml_blog",
        name="AWS Machine Learning Blog",
        kind="blog",
        scope="global",
        language="en",
        feed_url="https://aws.amazon.com/blogs/machine-learning/feed/",
        site_url="https://aws.amazon.com/blogs/machine-learning/",
        default_profile="mixto",
    ),
    AISource(
        id="simon_willison",
        name="Simon Willison's Weblog",
        kind="blog",
        scope="global",
        language="en",
        feed_url="https://simonwillison.net/atom/everything/",
        site_url="https://simonwillison.net/",
        default_profile="tecnico",
    ),
    AISource(
        id="mit_tech_review",
        name="MIT Technology Review (AI)",
        kind="news",
        scope="global",
        language="en",
        feed_url="https://www.technologyreview.com/topic/artificial-intelligence/feed",
        site_url="https://www.technologyreview.com/topic/artificial-intelligence/",
        default_profile="negocio",
    ),
    # Perú y Latam (RSS directos + consultas temáticas)
    AISource(
        id="gestion_pe",
        name="Diario Gestión (Perú)",
        kind="news",
        scope="peru_latam",
        language="es",
        feed_url="https://gestion.pe/arc/outboundfeeds/rss/?outputType=xml",
        site_url="https://gestion.pe/",
        default_profile="negocio",
    ),
    AISource(
        id="elcomercio_pe",
        name="El Comercio (Perú)",
        kind="news",
        scope="peru_latam",
        language="es",
        feed_url="https://elcomercio.pe/arc/outboundfeeds/rss/?outputType=xml",
        site_url="https://elcomercio.pe/",
        default_profile="negocio",
    ),
    AISource(
        id="peru_latam_gnews",
        name="Radar Perú y Latam",
        kind="news",
        scope="peru_latam",
        language="es",
        feed_url="google_news_peru_latam",
        site_url="https://news.google.com/",
        default_profile="negocio",
    ),
]

SOURCES_BY_ID: Dict[str, AISource] = {s.id: s for s in CURATED_SOURCES}

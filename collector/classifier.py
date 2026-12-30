"""Clasificador de casos de uso de IA: industria, patrón, perfil (negocio/técnico) y stack."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List

INDUSTRIES: Dict[str, Dict[str, object]] = {
    "negocios_operaciones": {
        "label": "Negocios y Operaciones",
        "keywords": (
            "empresa", "empresas", "negocio", "enterprise", "workflow", "supply chain",
            "logística", "logistica", "operaciones", "erp", "crm", "productividad", "productivity",
            "customer support", "atención al cliente", "atencion al cliente", "soporte", "automation",
            "automatización", "automatizacion", "pymes", "startup", "corporativo",
        ),
    },
    "desarrollo_software": {
        "label": "Software e Ingeniería",
        "keywords": (
            "coding", "code", "developer", "developers", "software", "github", "api", "sdk",
            "programación", "programacion", "desarrollo", "debugging", "devops", "cli", "ide",
            "cursor", "copilot", "python", "typescript", "deploy", "architecture", "testing",
        ),
    },
    "banca_finanzas": {
        "label": "Banca y Finanzas",
        "keywords": (
            "banco", "bancos", "banca", "bancario", "bcp", "interbank", "bbva", "scotiabank",
            "finanzas", "fintech", "banking", "financial", "fraude", "fraud",
            "riesgo", "risk", "crédito", "credito", "auditoría", "auditoria", "contabilidad",
            "pagos", "payments", "inversión", "inversion", "seguros", "insurance",
        ),
    },
    "marketing_ventas": {
        "label": "Marketing, Ventas y Retail",
        "keywords": (
            "marketing", "ventas", "sales", "retail", "e-commerce", "ecommerce", "comercio electrónico",
            "publicidad", "ads", "contenido", "seo", "personalización", "personalizacion", "cliente",
            "campaña", "campana", "marca", "brand", "diseño", "design",
        ),
    },
    "salud_ciencia": {
        "label": "Salud y Ciencia",
        "keywords": (
            "salud", "health", "healthcare", "médico", "medico", "hospital", "clínica", "clinica",
            "diagnóstico", "diagnostico", "pharma", "biotech", "ciencia", "science", "research",
            "investigación", "investigacion", "proteínas", "medicina",
        ),
    },
    "educacion_legal": {
        "label": "Educación, Legal y Sector Público",
        "keywords": (
            "educación", "educacion", "education", "universidad", "escuela", "aprendizaje", "learning",
            "legal", "abogados", "contratos", "compliance", "gobierno", "estado", "sector público",
            "public sector", "justicia", "regulación", "regulacion",
        ),
    },
    "industria_mineria": {
        "label": "Industria, Minería y Energía",
        "keywords": (
            "minería", "mineria", "mining", "energía", "energia", "energy", "manufactura",
            "manufacturing", "robótica", "robotica", "robotics", "agro", "agricultura",
            "mantenimiento predictivo", "industrial", "drones", "satelital",
        ),
    },
}

AI_PATTERNS: Dict[str, Dict[str, object]] = {
    "agentes": {
        "label": "Agentes y Automatización",
        "keywords": (
            "agent", "agents", "agente", "agentes", "agentic", "mcp", "tool use", "workflow",
            "n8n", "langgraph", "crewai", "autogen", "automatización", "automatizacion", "autonomous",
        ),
    },
    "rag_conocimiento": {
        "label": "RAG y Gestión Documental",
        "keywords": (
            "rag", "retrieval", "vector", "embeddings", "knowledge base", "búsqueda semántica",
            "documentos", "pdf", "notebooklm", "search", "grounding", "memory", "context",
        ),
    },
    "multimodal_creativo": {
        "label": "Multimodal (Voz, Imagen y Video)",
        "keywords": (
            "video", "image", "imagen", "imágenes", "audio", "voice", "voz", "speech", "multimodal",
            "vision", "visión", "veo", "sora", "imagen 3", "midjourney", "avatar", "realtime voice",
        ),
    },
    "copilotos_asistentes": {
        "label": "Copilotos y Asistentes",
        "keywords": (
            "copilot", "copiloto", "assistant", "asistente", "chatbot", "chat", "workspace",
            "productivity", "productividad", "tutor", "helpdesk", "customer service",
        ),
    },
    "modelos_infra": {
        "label": "Modelos, Fine-Tuning e Infra",
        "keywords": (
            "fine-tuning", "finetuning", "open source", "open-source", "weights", "inference",
            "benchmark", "evals", "evaluation", "reasoning", "distillation", "quantization",
            "local llm", "ollama", "vllm", "gpu", "cloud run", "vertex ai", "bedrock",
        ),
    },
}

TOOLS_PATTERNS = [
    (r"\bGemini(?:\s+\d+(?:\.\d+)?)?\b", "Gemini"),
    (r"\bClaude(?:\s+\d+(?:\.\d+)?)?\b", "Claude"),
    (r"\bChatGPT\b|\bGPT-\d[\w.-]*\b|\bOpenAI\b", "OpenAI / GPT"),
    (r"\bVertex\s+AI\b", "Vertex AI"),
    (r"\bBedrock\b", "AWS Bedrock"),
    (r"\bHugging\s*Face\b", "Hugging Face"),
    (r"\bn8n\b", "n8n"),
    (r"\bMCP\b|Model Context Protocol", "MCP"),
    (r"\bRAG\b", "RAG"),
    (r"\bNotebookLM\b", "NotebookLM"),
    (r"\bLangGraph\b|\bLangChain\b", "LangChain/Graph"),
    (r"\bCursor\b", "Cursor"),
    (r"\bLlama\s*\d?\b", "Llama"),
    (r"\bDeepSeek\b", "DeepSeek"),
    (r"\bQwen\b", "Qwen"),
    (r"\bOllama\b", "Ollama"),
    (r"\bPython\b", "Python"),
    (r"\bCloud Run\b", "Cloud Run"),
    (r"\bFirebase\b", "Firebase"),
    (r"\bCopilot\b", "Copilot"),
]

AI_RELEVANCE_TERMS = (
    "ai", "ia", "inteligencia artificial", "artificial intelligence", "generative ai",
    "ia generativa", "llm", "llms", "gemini", "claude", "chatgpt", "openai", "anthropic",
    "agent", "agente", "agentes", "agentic", "rag", "mcp", "machine learning",
    "deep learning", "vertex ai", "bedrock", "hugging face", "notebooklm", "deepseek",
    "llama", "qwen", "ollama", "n8n", "copilot", "copiloto", "prompt", "fine-tuning",
    "multimodal", "neural", "transformer", "diffusion", "veo", "sora",
)

BUSINESS_SIGNALS = (
    "empresa", "empresas", "negocio", "business", "enterprise", "customer", "clientes",
    "roi", "banco", "banca", "retail", "minería", "salud", "educación", "case study",
    "caso de uso", "producción", "production", "estrategia", "adopción", "adoption",
    "perú", "peru", "latam", "productividad", "ventas", "marketing", "operaciones",
)

TECH_SIGNALS = (
    "tutorial", "how to", "cómo crear", "como crear", "build", "code", "código", "codigo",
    "api", "sdk", "github", "python", "mcp", "rag", "fine-tuning", "evals", "benchmark",
    "open source", "open-source", "architecture", "arquitectura", "deploy", "cli",
    "agentic", "langgraph", "n8n", "ollama", "inference", "weights",
)

PERU_LATAM_TERMS = (
    "peru", "perú", "lima", "latam", "latinoamerica", "latinoamérica", "américa latina",
    "america latina", "peruano", "peruana", "bcp", "interbank", "bbva peru", "scotiabank",
    "sunat", "indecopi", "minedu", "minsa", "arequipa", "trujillo", "colombia", "chile", "mexico",
)


@dataclass
class UseCaseClassification:
    is_relevant: bool
    industry: str
    industry_label: str
    pattern: str
    pattern_label: str
    profile: str  # "negocio" | "tecnico" | "mixto"
    profile_label: str
    scope: str  # "peru_latam" | "global"
    tools: List[str]
    summary: str


def _normalize(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _has_term(norm_text: str, term: str) -> bool:
    nterm = _normalize(term).strip()
    if not nterm:
        return False
    return re.search(rf"(?<![a-z0-9]){re.escape(nterm)}(?![a-z0-9])", norm_text) is not None


def extract_tools(text: str) -> List[str]:
    found: List[str] = []
    seen = set()
    for pat, label in TOOLS_PATTERNS:
        if re.search(pat, text or "", flags=re.I):
            if label.lower() not in seen:
                seen.add(label.lower())
                found.append(label)
    return found[:6]


def classify_use_case(
    title: str,
    description: str,
    default_scope: str = "global",
    default_profile: str = "mixto",
) -> UseCaseClassification:
    clean_title = re.sub(r"\s+[-|]\s+[^-|]{2,45}$", "", (title or "").strip()).strip()
    full_text = f"{clean_title}. {description or ''}".strip()
    norm = _normalize(full_text)
    norm_title = _normalize(clean_title)

    is_relevant = any(_has_term(norm, term) for term in AI_RELEVANCE_TERMS)

    # Industria
    best_ind = "negocios_operaciones"
    best_ind_score = 0
    for ind_id, meta in INDUSTRIES.items():
        s = sum(3 if _has_term(norm_title, str(k)) else (1 if _has_term(norm, str(k)) else 0) for k in meta["keywords"])
        if s > best_ind_score:
            best_ind_score = s
            best_ind = ind_id

    # Patrón de IA
    best_pat = "copilotos_asistentes"
    best_pat_score = 0
    for pat_id, meta in AI_PATTERNS.items():
        s = sum(3 if _has_term(norm_title, str(k)) else (1 if _has_term(norm, str(k)) else 0) for k in meta["keywords"])
        if s > best_pat_score:
            best_pat_score = s
            best_pat = pat_id

    # Perfil: negocio vs tecnico vs mixto
    biz_score = sum(1 for t in BUSINESS_SIGNALS if _has_term(norm, t))
    tech_score = sum(1 for t in TECH_SIGNALS if _has_term(norm, t))
    if biz_score >= 2 and tech_score >= 2:
        profile = "mixto"
    elif tech_score > biz_score + 1:
        profile = "tecnico"
    elif biz_score > tech_score + 1:
        profile = "negocio"
    else:
        profile = default_profile

    profile_labels = {
        "negocio": "Negocios y Empresas",
        "tecnico": "Técnico y Builders",
        "mixto": "Mixto (Negocio + Técnico)",
    }

    # Alcance
    scope = "peru_latam" if (default_scope == "peru_latam" or any(_has_term(norm, t) for t in PERU_LATAM_TERMS)) else "global"

    tools = extract_tools(full_text)

    summary = re.sub(r"<[^>]+>", " ", description or "")
    summary = re.sub(r"\s+", " ", summary).strip()
    if len(summary) > 320:
        summary = summary[:317].rsplit(" ", 1)[0] + "..."
    if not summary:
        summary = clean_title

    return UseCaseClassification(
        is_relevant=is_relevant,
        industry=best_ind,
        industry_label=str(INDUSTRIES[best_ind]["label"]),
        pattern=best_pat,
        pattern_label=str(AI_PATTERNS[best_pat]["label"]),
        profile=profile,
        profile_label=profile_labels[profile],
        scope=scope,
        tools=tools,
        summary=summary,
    )

from .chatgpt import ChatGPTAdapter
from .google_mode import GoogleModeAdapter
from .google_overview import GoogleOverviewAdapter
from .perplexity import PerplexityAdapter

ADAPTERS = {a.ai_id: a for a in (ChatGPTAdapter(), GoogleOverviewAdapter(), GoogleModeAdapter(), PerplexityAdapter())}

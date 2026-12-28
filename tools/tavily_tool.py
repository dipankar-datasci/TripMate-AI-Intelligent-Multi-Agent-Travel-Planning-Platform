import os

from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()


def tavily_search(
    query: str,
    max_results: int = 5,
    max_content_length: int = 300
) -> str:
    """
    Search the web for travel-related information using Tavily.

    Returns formatted search results with titles, source URLs
    and concise content snippets.
    """

    # Validate query
    if not isinstance(query, str) or not query.strip():
        return "Search error: Please provide a valid query."

    # Validate maximum results
    if (
        not isinstance(max_results, int)
        or isinstance(max_results, bool)
        or not 1 <= max_results <= 5
    ):
        return "Search error: max_results must be between 1 and 5."

    # Validate content length
    if (
        not isinstance(max_content_length, int)
        or isinstance(max_content_length, bool)
        or max_content_length < 4
    ):
        return "Search error: Invalid content length."

    # Load and validate API key
    api_key = (os.getenv("TAVILY_API_KEY") or "").strip()

    if not api_key:
        return "Tavily API error: TAVILY_API_KEY is missing from .env."

    # Initialize client and perform search
    try:
        client = TavilyClient(api_key=api_key)

        response = client.search(
            query=query.strip(),
            max_results=max_results,
            search_depth="basic",
            include_answer=False,
            include_raw_content=False
        )

    except Exception as exc:
        return f"Tavily search failed: {type(exc).__name__}."

    # Validate API response
    if not isinstance(response, dict):
        return "Tavily returned an unexpected response format."

    search_results = response.get("results")

    if not isinstance(search_results, list):
        return "Tavily returned invalid search results."

    if not search_results:
        return "No relevant search results found."

    results = []

    # Format search results
    for result in search_results[:max_results]:

        if not isinstance(result, dict):
            continue

        title = result.get("title") or "Unknown title"
        url = result.get("url") or "Source URL unavailable"
        snippet = str(result.get("content") or "").strip()

        # Limit content length to reduce LLM token consumption
        if len(snippet) > max_content_length:
            truncated = snippet[:max_content_length - 3]
            snippet = truncated.rsplit(" ", 1)[0] or truncated
            snippet += "..."

        results.append(
            f"{len(results) + 1}. **{title}**\n"
            f"   Source: {url}\n"
            f"   Content: {snippet or 'No description available.'}"
        )

    return (
        "\n\n".join(results)
        if results
        else "No usable search results found."
    )
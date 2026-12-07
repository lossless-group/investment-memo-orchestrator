"""
Enhanced Research Agent with Web Search capability.

This version actively searches the web for company information instead of
just acknowledging data gaps.
"""

import json
import os
from typing import Dict, Any, List, Optional
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup

from ..state import MemoState, ResearchData
from ..llm_provider import complete
from ..artifacts import create_artifact_directory, save_research_artifacts
from ..versioning import VersionManager
from ..outline_loader import load_outline_for_state
from pathlib import Path
import yaml


def load_outline_sources_from_state(state: Dict) -> Dict[str, List[str]]:
    """
    Load preferred sources from outline based on state (supports custom outlines).

    Args:
        state: MemoState dict with investment_type, memo_mode, and optionally outline_name

    Returns:
        Dict mapping section names to list of @source strings
    """
    try:
        # Use the central outline loader that respects custom outline names
        outline = load_outline_for_state(state)

        # Extract preferred sources for each section
        sources_by_section = {}

        for section in outline.sections:
            section_name = section.name
            # Note: outline schema has section_vocabulary, not preferred_sources
            # We need to check if preferred_sources exists in the raw YAML
            # For now, return empty - sources are loaded per-section in perplexity researcher
            pass

        print(f"Loaded outline: {outline.metadata.outline_type} (v{outline.metadata.version})")
        return sources_by_section

    except Exception as e:
        print(f"Error loading outline sources: {e}")
        return {}


class WebSearchProvider:
    """Base class for web search providers."""

    def search(self, query: str, max_results: int = 10) -> List[Dict[str, str]]:
        """Search the web and return results."""
        raise NotImplementedError


class TavilyProvider(WebSearchProvider):
    """Tavily web search provider (optimized for AI agents)."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        try:
            from tavily import TavilyClient
            self.client = TavilyClient(api_key=api_key)
        except ImportError:
            raise ImportError("tavily-python not installed. Run: pip install tavily-python")

    def search(self, query: str, max_results: int = 10, sources: Optional[List[str]] = None) -> List[Dict[str, str]]:
        """
        Search using Tavily API.

        Args:
            query: Search query
            max_results: Maximum results to return
            sources: Optional list of @source strings (not used by Tavily, kept for compatibility)

        Returns:
            List of search results
        """
        # Note: Tavily doesn't support @ syntax for source targeting
        # The sources parameter is kept for API compatibility
        try:
            response = self.client.search(
                query=query,
                max_results=max_results,
                include_answer=True,
                include_raw_content=False
            )

            results = []
            # Add the AI-generated answer if available
            if response.get('answer'):
                results.append({
                    'title': 'AI Summary',
                    'url': 'tavily://summary',
                    'content': response['answer']
                })

            # Add search results
            for result in response.get('results', []):
                results.append({
                    'title': result.get('title', ''),
                    'url': result.get('url', ''),
                    'content': result.get('content', '')
                })

            return results
        except Exception as e:
            print(f"Tavily search error: {e}")
            return []


class DuckDuckGoProvider(WebSearchProvider):
    """DuckDuckGo web search provider (free, no API key required)."""

    def __init__(self):
        try:
            from duckduckgo_search import DDGS
            self.ddgs = DDGS()
        except ImportError:
            raise ImportError("duckduckgo-search not installed. Run: uv pip install duckduckgo-search")

    def search(self, query: str, max_results: int = 10, sources: Optional[List[str]] = None) -> List[Dict[str, str]]:
        """
        Search using DuckDuckGo (free, no API key).

        Args:
            query: Search query
            max_results: Maximum results to return
            sources: Optional list of @source strings (not used by DuckDuckGo)

        Returns:
            List of search results
        """
        try:
            results = []
            ddg_results = self.ddgs.text(query, max_results=max_results)

            for result in ddg_results:
                results.append({
                    'title': result.get('title', ''),
                    'url': result.get('href', ''),
                    'content': result.get('body', '')
                })

            return results
        except Exception as e:
            print(f"DuckDuckGo search error: {e}")
            return []


class PerplexityProvider(WebSearchProvider):
    """Perplexity API provider (excellent for research)."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        try:
            from openai import OpenAI
            self.client = OpenAI(
                api_key=api_key,
                base_url="https://api.perplexity.ai"
            )
            from ..as_of import as_of_client
            self.client = as_of_client(self.client)
        except ImportError:
            raise ImportError("openai not installed. Run: pip install openai")

    def search(
        self,
        query: str,
        max_results: int = 10,
        sources: Optional[List[str]] = None,
        disambiguation_context: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """
        Search using Perplexity API.

        Args:
            query: Search query
            max_results: Maximum results (not used for Perplexity)
            sources: Optional list of @source strings to append (e.g., ["@crunchbase", "@pitchbook"])
            disambiguation_context: Optional context to help disambiguate between companies with similar names

        Returns:
            List of search results
        """
        try:
            # Append sources to query if provided
            if sources:
                sources_str = " ".join(sources)
                enhanced_query = f"{query} {sources_str}"
                print(f"  Enhanced with sources: {sources_str}")
            else:
                enhanced_query = query

            # Build system prompt with disambiguation if provided
            system_prompt = "You are a research assistant providing detailed, cited information for investment analysis."
            if disambiguation_context:
                system_prompt += f"\n\nCRITICAL DISAMBIGUATION:\n{disambiguation_context}\n\nONLY return information about the CORRECT company. If search results contain data about a DIFFERENT company with a similar name, DISCARD that data and state that you could not find information for the correct entity."

            response = self.client.chat.completions.create(
                model="sonar-pro",  # Perplexity Sonar Pro for advanced research with citations
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": enhanced_query}
                ]
            )

            content = response.choices[0].message.content

            # Perplexity returns a single comprehensive answer with citations
            return [{
                'title': 'Perplexity Research',
                'url': 'perplexity://research',
                'content': content
            }]
        except Exception as e:
            print(f"Perplexity search error: {e}")
            return []


def fetch_website(url: str) -> Optional[str]:
    """Fetch and extract text from a website."""
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(url, follow_redirects=True)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()

            # Get text
            text = soup.get_text()

            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = ' '.join(chunk for chunk in chunks if chunk)

            # Limit to first 5000 characters
            return text[:5000]
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None


def generate_queries_from_deck(company_name: str, deck_data: Dict[str, Any], company_url: Optional[str] = None) -> List[str]:
    """
    Generate targeted search queries based on deck gaps.

    Args:
        company_name: Name of the company
        deck_data: Deck analysis data
        company_url: Company website URL for entity disambiguation

    Returns:
        List of search queries tailored to fill gaps
    """
    # Extract domain for entity disambiguation
    domain_hint = ""
    if company_url:
        parsed = urlparse(company_url)
        domain_hint = f"site:{parsed.netloc}" if parsed.netloc else ""

    queries = [f"{company_name} {domain_hint} company overview".strip()]

    # Add queries for missing information
    if not deck_data.get("team_members") or deck_data.get("team_members") == "Not mentioned":
        queries.append(f"{company_name} {domain_hint} founders team background LinkedIn".strip())

    if not deck_data.get("market_size") or deck_data.get("market_size") == "Not mentioned":
        queries.append(f"{company_name} {domain_hint} market size TAM SAM industry analysis".strip())

    if not deck_data.get("traction_metrics") or deck_data.get("traction_metrics") == "Not mentioned":
        queries.append(f"{company_name} {domain_hint} revenue customers traction metrics".strip())

    # Always verify claimed traction and get recent news
    queries.append(f"{company_name} {domain_hint} latest news funding announcements 2024".strip())
    queries.append(f"{company_name} {domain_hint} funding investors Crunchbase".strip())

    return queries


def research_agent_enhanced(state: MemoState) -> Dict[str, Any]:
    """
    Enhanced Research Agent with web search capability.

    Actively searches for company information across multiple sources:
    - General web search for company info
    - Company website
    - Funding databases (Crunchbase, PitchBook via search)
    - Team information (LinkedIn via search)
    - News and press releases

    NEW: Deck-aware research - adjusts queries based on deck analysis gaps.

    Args:
        state: Current memo state containing company_name

    Returns:
        Updated state with research data populated
    """
    company_name = state["company_name"]
    deck_analysis = state.get("deck_analysis")
    investment_type = state.get("investment_type", "direct")

    # NEW: Get company context from state (from JSON input file)
    company_description = state.get("company_description")
    company_url = state.get("company_url")
    company_stage = state.get("company_stage")
    research_notes = state.get("research_notes")
    disambiguation_excludes = state.get("disambiguation_excludes", [])

    # Display loaded context
    if company_description:
        print(f"Using company description: {company_description[:80]}...")
    if company_url:
        print(f"Using company URL: {company_url}")
    if research_notes:
        print(f"Research focus: {research_notes[:80]}...")

    # Build disambiguation context for Perplexity searches
    # This helps prevent confusion with similarly-named companies
    disambiguation_context = None
    if company_description or company_url:
        disambiguation_parts = [f"Target company: {company_name}"]
        if company_description:
            disambiguation_parts.append(f"Description: {company_description}")
        if company_url:
            parsed = urlparse(company_url)
            domain = parsed.netloc if parsed.netloc else company_url
            disambiguation_parts.append(f"Website: {company_url}")
            disambiguation_parts.append(f"Domain: {domain}")
        if research_notes:
            disambiguation_parts.append(f"Notes: {research_notes}")

        # Explicit exclusion list for commonly confused entities
        if disambiguation_excludes and len(disambiguation_excludes) > 0:
            exclusion_block = f"""
WARNING — COMMONLY CONFUSED ORGANIZATIONS:
Research agents often find similar-sounding organizations, then incorrectly include
information about them in the research. The following have been identified as confusing
and require disambiguation. These are NOT {company_name}:
"""
            for domain in disambiguation_excludes:
                exclusion_block += f"- {domain} — This is a DIFFERENT organization, NOT {company_name}\n"
            exclusion_block += f"""
MANDATORY RULES FOR DISAMBIGUATION:
1. Do NOT include any information sourced from the domains listed above.
2. Do NOT reference, cite, or describe the organizations at those domains.
3. If a search result comes from one of those domains, SKIP IT entirely.
4. If you cannot find information about {company_name} specifically (website: {company_url or 'see description'}),
   say "Data not available" rather than substituting information from a similar-sounding organization.
5. The ONLY correct company is at {company_url or 'the URL in the description'}.
"""
            disambiguation_parts.append(exclusion_block)
            print(f"Exclusion list added: {', '.join(disambiguation_excludes)}")

        disambiguation_context = "\n".join(disambiguation_parts)
        print(f"Disambiguation context built for entity verification")

    # NEW: Load preferred sources from outlines (respects custom outline_name from state)
    print(f"\nLoading preferred sources from {investment_type} investment outline...")
    outline_sources = load_outline_sources_from_state(state)

    # Aggregate sources from key research sections
    # Research phase is comprehensive, so combine sources from multiple sections
    aggregated_sources = set()
    key_sections = ["Executive Summary", "Business Overview", "Market Context", "Team", "Traction & Milestones"]

    for section in key_sections:
        if section in outline_sources:
            aggregated_sources.update(outline_sources[section])

    # Convert to list for use in queries
    research_sources = list(aggregated_sources) if aggregated_sources else None

    if research_sources:
        print(f"Using aggregated sources: {' '.join(research_sources)}")
    else:
        print("No preferred sources loaded - using default queries")

    # Get configuration
    provider_name = os.getenv("RESEARCH_PROVIDER", "tavily").lower()
    max_results = int(os.getenv("MAX_SEARCH_RESULTS", "10"))

    # Initialize search provider
    search_provider = None

    if provider_name == "tavily":
        tavily_key = os.getenv("TAVILY_API_KEY")
        if tavily_key:
            search_provider = TavilyProvider(tavily_key)
        else:
            print("Warning: TAVILY_API_KEY not set, trying fallback providers...")
            # Try Perplexity as first fallback
            perplexity_key = os.getenv("PERPLEXITY_API_KEY")
            if perplexity_key:
                print("  Using Perplexity as fallback")
                search_provider = PerplexityProvider(perplexity_key)
            else:
                # Try DuckDuckGo as free fallback (no API key needed)
                try:
                    print("  Using DuckDuckGo as free fallback (no API key required)")
                    search_provider = DuckDuckGoProvider()
                except ImportError:
                    print("  DuckDuckGo not available. Install with: uv pip install duckduckgo-search")
                    print("  Falling back to Claude-only research")

    elif provider_name == "perplexity":
        perplexity_key = os.getenv("PERPLEXITY_API_KEY")
        if perplexity_key:
            search_provider = PerplexityProvider(perplexity_key)
        else:
            print("Warning: PERPLEXITY_API_KEY not set, trying DuckDuckGo fallback...")
            try:
                search_provider = DuckDuckGoProvider()
                print("  Using DuckDuckGo as free fallback")
            except ImportError:
                print("  DuckDuckGo not available, falling back to Claude-only research")

    elif provider_name == "duckduckgo":
        # Explicit DuckDuckGo selection (free, no API key)
        try:
            search_provider = DuckDuckGoProvider()
            print("Using DuckDuckGo search (free, no API key required)")
        except ImportError:
            print("Warning: duckduckgo-search not installed. Run: uv pip install duckduckgo-search")
            print("Falling back to Claude-only research")

    # Gather research from multiple sources
    research_context = []
    search_result_urls: List[str] = []

    # NEW: Add company website as first source if URL provided
    if company_url:
        try:
            print(f"Fetching company website: {company_url}")
            website_content = fetch_website(company_url)
            if website_content:
                research_context.append(f"Source: Company Website ({company_url})\n{website_content}\n")
        except Exception as e:
            print(f"Warning: Could not fetch company website: {e}")

    if search_provider:
        # NEW: Generate targeted queries based on deck analysis
        if deck_analysis:
            print(f"Deck analysis available - generating targeted queries to fill gaps...")
            search_queries = generate_queries_from_deck(company_name, deck_analysis, company_url)
        else:
            # Enhanced queries using company description and research notes
            # CRITICAL: Include domain/URL for entity disambiguation
            domain_hint = ""
            if company_url:
                # Extract domain from URL (e.g., "savahq.com" from "https://www.savahq.com")
                parsed = urlparse(company_url)
                domain_hint = f"site:{parsed.netloc}" if parsed.netloc else ""

            search_queries = [
                f"{company_name} {domain_hint} company founders technology product".strip()
            ]

            # Add description-based query if available
            if company_description:
                # Extract key terms from description for better search
                search_queries.append(f"{company_name} {domain_hint} {company_description[:50]}".strip())

            # Standard queries
            search_queries.extend([
                f"{company_name} {domain_hint} funding investors {company_stage or 'Series A seed'} Crunchbase".strip(),
                f"{company_name} {domain_hint} founders CEO team LinkedIn background".strip(),
                f"{company_name} {domain_hint} news announcement partnership 2024".strip()
            ])

            # Add research notes focus if provided
            if research_notes:
                search_queries.append(f"{company_name} {domain_hint} {research_notes[:80]}".strip())

        # Execute searches — through the deal's search ledger, so a query already
        # answered within its TTL is not paid for again
        # (context-v/specs/Reuse-and-Augment-Research-Across-Runs.md).
        from ..research_ledger import ResearchLedger, cached_search, ledger_path_for_state
        ledger = ResearchLedger(ledger_path_for_state(state))
        for idx, query in enumerate(search_queries, 1):
            print(f"Search {idx}/{len(search_queries)}: {query}...")
            limit = 5 if idx > 1 else max_results

            # Pass sources and disambiguation to search provider (only Perplexity supports these currently)
            if isinstance(search_provider, PerplexityProvider):
                run_search = lambda q=query, n=limit: search_provider.search(  # noqa: E731
                    q, max_results=n, sources=research_sources,
                    disambiguation_context=disambiguation_context,
                )
            else:
                run_search = lambda q=query, n=limit: search_provider.search(q, max_results=n)  # noqa: E731
            results = cached_search(state, "company_research", query, provider_name, run_search, ledger=ledger)
            search_result_urls.extend(r.get("url", "") for r in results)

            for r in results:
                research_context.append(f"Source: {r['title']} ({r['url']})\n{r['content']}\n")

    # Compile research context
    research_text = "\n\n---\n\n".join(research_context) if research_context else "No web search results available."

    # Use Claude to synthesize the research
    system_prompt = """You are an investment research specialist synthesizing web search results into structured company data.

Your task is to extract and organize information from web search results into a structured JSON format for investment analysis.

CRITICAL INSTRUCTIONS:
1. Use ONLY information found in the provided search results
2. Do NOT fabricate or infer information not present in sources
3. For missing data, explicitly mark as "Data not available" or leave as empty array/object
4. Include source citations for all claims
5. Be specific with numbers, dates, and names when available
6. **ENTITY DISAMBIGUATION**: If a company URL is provided, VERIFY that search results are about the CORRECT company by checking if sources mention or link to that URL/domain. DISCARD results about companies with the same name but different websites

OUTPUT FORMAT: Return structured JSON matching this schema:
{
  "company": {
    "name": "...",
    "stage": "...",
    "hq_location": "...",
    "website": "...",
    "founded_year": "...",
    "founders": [{"name": "...", "title": "...", "background": "..."}]
  },
  "market": {
    "tam": "...",
    "growth_rate": "...",
    "sources": ["..."],
    "dynamics": ["..."]
  },
  "technology": {
    "description": "...",
    "product_status": "...",
    "roadmap": ["..."]
  },
  "team": {
    "founders": ["..."],
    "key_hires": ["..."],
    "team_size": "...",
    "assessment": "..."
  },
  "traction": {
    "revenue": "...",
    "customers": "...",
    "partnerships": ["..."],
    "milestones": ["..."]
  },
  "funding": {
    "current_round": "...",
    "amount_raising": "...",
    "valuation": "...",
    "total_raised": "...",
    "prior_rounds": ["..."],
    "notable_investors": ["..."]
  },
  "sources": ["..."]
}

Be thorough but honest about data gaps. Quality over completeness."""

    # NEW: Include deck analysis context if available
    deck_context = ""
    if deck_analysis:
        deck_context = f"""
PITCH DECK ANALYSIS:
The following information was extracted from the company's pitch deck:
{json.dumps(deck_analysis, indent=2)}

Use this as a baseline, but prioritize web search results for verification and additional details.
Note any discrepancies between deck claims and external sources.
"""

    # NEW: Include company context from input JSON
    company_context = ""
    if company_description or research_notes:
        company_context = "\nCOMPANY CONTEXT:\n"
        if company_description:
            company_context += f"Description: {company_description}\n"
        if company_stage:
            company_context += f"Stage: {company_stage}\n"
        if research_notes:
            company_context += f"Research Focus: {research_notes}\n"
        company_context += "\nUse this context to guide your research synthesis, but verify all claims with search results.\n"

    # Build target company identity section
    target_identity = f"TARGET COMPANY: {company_name}"
    if company_url:
        target_identity += f"\nOFFICIAL WEBSITE: {company_url}"
        target_identity += f"\n\n**CRITICAL**: Only use search results that are clearly about {company_name} from {company_url}. If sources mention a different company with the same name but a different website, DISCARD those results."

    user_prompt = f"""Analyze the following web search results about {company_name} and extract structured company data for investment analysis.

{target_identity}

{company_context}
{deck_context}

WEB SEARCH RESULTS:
{research_text}

Extract and organize this information into the JSON schema provided in your system prompt. Focus on:
1. Company fundamentals (stage, location, founding team)
2. Technology and product details
3. Market context and opportunity
4. Traction metrics and milestones
5. Funding history and investors
6. Team backgrounds and expertise
{f"7. PRIORITY: {research_notes}" if research_notes else ""}

Return valid JSON only."""

    # Reuse gate: if the synthesis would be fed exactly what the prior version's
    # was (same result URLs, same notes, same company facts), its output still
    # stands. Website text is excluded: it varies run to run without meaning.
    from ..reuse_gate import fingerprint as _fingerprint, fresh_requested, load_prior_json, note, reuse_disabled
    from ..utils import get_output_dir_from_state as _out_dir
    try:
        _output_dir = _out_dir(state)
    except Exception:  # noqa: BLE001
        _output_dir = state.get("output_dir")
    inputs_fp = _fingerprint({
        "company_url": company_url, "description": company_description, "stage": company_stage,
        "notes": research_notes, "deck": bool(deck_analysis), "results": search_result_urls,
    })
    prior_research = None if (fresh_requested(state) or reuse_disabled()) else load_prior_json(_output_dir, "1-research.json")
    if prior_research and prior_research.get("inputs_fingerprint") == inputs_fp:
        note(_output_dir, "company research", "reused",
             f"same {len(search_result_urls)} search results and deal inputs as the prior version; no synthesis")
        try:
            save_research_artifacts(_output_dir, prior_research)
        except Exception as e:  # noqa: BLE001
            print(f"Warning: Could not save research artifacts: {e}")
        return {
            "research": ResearchData(**prior_research),
            "messages": [f"Research reused for {company_name} (inputs unchanged)"],
        }
    note(_output_dir, "company research", "ran",
         "no prior research" if not prior_research else "search results or deal inputs changed")

    print("Synthesizing research with Claude...")
    # System prompt folded into the body. It carries the closed-corpus rule —
    # "use ONLY information found in the provided search results" — and the JSON
    # schema. The CLI path substitutes its own system prompt, so leaving those in
    # the system role would drop the anti-fabrication constraint on exactly the
    # provider this pipeline prefers.
    completion = complete(
        f"{system_prompt}\n\n---\n\n{user_prompt}",
        max_tokens=4000,
        model=os.getenv("DEFAULT_MODEL", "claude-sonnet-5-5"),
        timeout=600,
    )
    if not completion.ok:
        raise ValueError(
            f"Research synthesis failed: {completion.error or 'empty response'} "
            f"(provider={completion.provider})"
        )

    # Parse response as JSON
    try:
        research_data = json.loads(completion.text)
    except json.JSONDecodeError:
        # Try to extract JSON from markdown code block
        content = completion.text
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
            research_data = json.loads(json_str)
        elif "```" in content:
            json_start = content.find("```") + 3
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
            research_data = json.loads(json_str)
        else:
            raise ValueError(f"Could not parse research data as JSON: {content[:200]}...")

    # ══════════════════════════════════════════════════════════════════
    # MECHANICAL DISAMBIGUATION ENFORCEMENT
    # The LLM may have ignored disambiguation instructions and included
    # data from wrong-company domains. Override known fields and warn.
    # ══════════════════════════════════════════════════════════════════
    if company_url and "company" in research_data:
        llm_website = research_data["company"].get("website", "")
        if llm_website and llm_website != company_url:
            # Check if the LLM returned a disambiguation-excluded URL
            llm_domain = llm_website.replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/").split("/")[0]
            is_excluded = any(llm_domain == excl or excl in llm_domain for excl in disambiguation_excludes)
            if is_excluded:
                print(f"  ⚠️  DISAMBIGUATION OVERRIDE: LLM returned website '{llm_website}' which is an excluded domain")
                print(f"     Forcing correct website: {company_url}")
            else:
                print(f"  ⚠️  DISAMBIGUATION OVERRIDE: LLM returned website '{llm_website}', expected '{company_url}'")
                print(f"     Forcing correct website: {company_url}")
        # Always force the known-correct URL from state
        research_data["company"]["website"] = company_url

    if company_name and "company" in research_data:
        # Force the correct company name (LLM may have used the wrong entity's name)
        llm_name = research_data["company"].get("name", "")
        if llm_name and company_name.lower() not in llm_name.lower():
            print(f"  ⚠️  DISAMBIGUATION OVERRIDE: LLM returned company name '{llm_name}', expected '{company_name}'")
            research_data["company"]["name"] = company_name

    # Add web search metadata to research data
    if search_provider:
        research_data["web_search_metadata"] = {
            "provider": provider_name,
            "queries_count": 4,  # We ran 4 searches
            "total_results": len(research_context)
        }

    research_data["inputs_fingerprint"] = inputs_fp

    # Save research artifacts
    try:
        from ..utils import get_output_dir_from_state

        output_dir = get_output_dir_from_state(state)

        # Save research artifacts
        save_research_artifacts(output_dir, research_data)

        print(f"Research artifacts saved to: {output_dir}")
    except Exception as e:
        print(f"Warning: Could not save research artifacts: {e}")

    # Update state
    return {
        "research": ResearchData(**research_data),
        "messages": [f"Research completed for {company_name} (web search + synthesis)"]
    }

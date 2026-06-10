# Enhance Market Researcher Spec

## Why
The user asked if the `MarketResearcherAgent` implementation aligns with `design.md` and `agent.md`. Upon review, the current implementation is a **simulation** (mock) that generates fake trends using the LLM's internal knowledge.
The design documents (`agent.md` specifically) explicitly require:
1.  **DuckDuckGo Search**: For real-time trend scanning.
2.  **Web Crawling (BeautifulSoup)**: For scraping specific platforms (Qidian, Jinjiang) to get real data.
3.  **Data Analysis**: Using LLM to analyze the *fetched* data, not just hallucinate it.

The current implementation in `src/agents/market_researcher.py` is:
```python
system_prompt = """...由于无法联网，请基于你作为LLM的内部知识库来模拟当前的市场趋势..."""
```
This is a gap. To fulfill the "Full Implementation" request, we must add real web search and scraping capabilities.

## What Changes
- **Dependencies**: Add `duckduckgo-search`, `requests`, `beautifulsoup4` to `requirements.txt`.
- **Market Researcher Agent**:
    - Add `search_trends(keyword)` method using DuckDuckGo.
    - Add `scrape_rankings(platform)` method (simplified for MVP, targeting a generic or mockable structure if real sites have anti-bot; but we should try a basic legitimate request).
    - Update `run` method to:
        1.  Execute search/scrape.
        2.  Feed *raw data* into the LLM prompt.
        3.  Generate the report based on *real data*.

## Impact
- **Realism**: Market reports will reflect actual current internet trends (to the extent DDG finds them).
- **Latency**: Agent execution will take longer due to network requests.
- **Reliability**: External sites might block requests or change structure. We need error handling (fallback to simulation if network fails).

## ADDED Requirements

### Requirement: Real-time Search
The Market Researcher SHALL use DuckDuckGo to search for keywords like "{Genre} novel trends 2024/2025".

### Requirement: Data-Driven Analysis
The Market Researcher SHALL provide the raw search results to the LLM to generate the analysis, rather than relying solely on internal training data.

## Tasks

- [ ] Task 1: Add Dependencies
    - [ ] SubTask 1.1: Add `duckduckgo-search`, `requests`, `beautifulsoup4` to `requirements.txt`.
    - [ ] SubTask 1.2: Install dependencies.

- [ ] Task 2: Enhance Market Researcher Agent
    - [ ] SubTask 2.1: Implement `search_web(query)` using `duckduckgo_search`.
    - [ ] SubTask 2.2: Update `run` method to gather data before prompting LLM.
    - [ ] SubTask 2.3: Add fallback mechanism (if search fails, use internal knowledge).

- [ ] Task 3: Verification
    - [ ] SubTask 3.1: Verify agent generates reports with specific, recent examples found online.

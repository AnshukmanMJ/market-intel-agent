# Agent Registry

## web_researcher
- **Scope trigger**: `competitors` in research_scope
- **Tools**: `tavily_search` (3 parallel queries)
- **Model**: `SUBAGENT_MODEL` (haiku)
- **Output**: Market positioning, product intelligence, competitive news

## sec_analyst
- **Scope trigger**: `financials` in research_scope
- **Tools**: `sec_edgar` (10-K, 10-Q, 8-K filings)
- **Model**: `SUBAGENT_MODEL` (haiku)
- **Output**: Revenue trends, R&D spend, risk factors, M&A signals

## patent_scout
- **Scope trigger**: `patents` in research_scope
- **Tools**: `patent_api` (PatentsView API)
- **Model**: `SUBAGENT_MODEL` (haiku)
- **Output**: IP portfolio summary, filing velocity, tech focus areas

## sentiment_analyst
- **Scope trigger**: `news` in research_scope
- **Tools**: `tavily_search` (3 news/sentiment queries)
- **Model**: `SUBAGENT_MODEL` (haiku)
- **Output**: Sentiment score (-1 to +1), narrative themes, reputational risks

## report_synthesizer
- **Trigger**: All scoped agents complete + guardrails pass
- **Tools**: None (synthesis only)
- **Model**: `SYNTHESIS_MODEL` (opus)
- **Output**: Full structured competitive intelligence report with citations

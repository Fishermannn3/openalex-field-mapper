# Field Mapper

When I start reading about a new topic I never know who the main people are or which sub-areas exist. This tool does that first pass for me: you give it a topic, it pulls the most cited papers from [OpenAlex](https://openalex.org) and builds two networks from them.

- co-authorship: who writes with whom
- concepts: which sub-topics show up together

Then it finds the central authors, splits the field into communities, labels each community by the concepts its members write about, and gives a short reading list plus "who else to look at" suggestions. Networks are exported to Gephi (.gexf).

Papers are loaded through the OpenAlex API with cursor pagination. I tried it on social network analysis, recommender systems and sentiment analysis.

## Files

- `field_mapper.ipynb` - the full walkthrough, step by step
- `field_mapper_pipeline.py` - the same pipeline as one script

## Running

```
pip install requests pandas networkx matplotlib
python field_mapper_pipeline.py
```

Put your email into `MAILTO`. OpenAlex now also gives a free API key with a bigger daily limit; without it the requests share a small budget per IP, so a full run can hit the limit.

Python, requests, pandas, networkx, Gephi.

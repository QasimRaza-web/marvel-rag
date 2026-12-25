# Marvel RAG Chatbot

A chatbot that answers questions about Marvel using text from the
Marvel Database wiki, and shows which pages each answer came from.

## Data

- Source: Marvel Database (marvel.fandom.com), dump of 27 November 2026
- Licence of the wiki text: CC BY-SA
- Articles kept after cleaning: 195,269

This is an unofficial fan project, not affiliated with Marvel.

## Results (full wiki)

- Articles: 195,269
- Passages: 349,371
- Index size: ___ (vectors) and ___ (keywords)
- Answer score: 90% on 46 answerable questions, graded by hand
- The right page reached the AI for 93% of those questions

Known limit: vague descriptions without a name, such as
"the green guy", often fail.
# Mizan AI: narration script (English)

**Voice:** one presenter, a university student. Calm, clear, conversational.
**Markers:** `[pause]` = about 0.8 s · `[long pause]` = about 1.5 s, used at the end of each scene.
**Demo Mode:** the recording runs without an API key. AI decisions and wording are scripted
(clearly labelled on screen); tool calls, the ledger and the exchange-rate API are real.
**Timestamps** are written by `tools/timeline.py` and match the silent video. After the Gemini
audio is generated, each scene is re-timed to its audio file.

---

### Scene 1: Intro · 0:00–0:16

Hi, and welcome. [pause] This is **Mizan AI**, your intelligent personal finance agent.
"Mizan" means "balance" in Arabic. [long pause]

### Scene 2: The problem · 0:16–0:52

Why build this? [pause] Most people know they should track their spending, but very few do. [pause]
Typing a category and a date for every coffee gets boring, and a simple question like
"how much did I spend on food?" needs formulas. [pause]
Many people here also mix Arabic and English, and sometimes pay in other currencies. [pause]
With Mizan, you write one normal sentence, and the agent does the rest. [long pause]

### Scene 3: AI platform and Demo Mode · 0:52–1:39
The agent is designed to run on **Google Gemini**, for three reasons. [pause]
It supports **function calling**, so it can choose a tool and fill in the details while my code
does the real work. [pause] It understands Arabic well. [pause] And it needs only one free API key. [pause]
For this recording, I'm using Mizan's **Demo Mode**, which runs without any key. [pause]
In Demo Mode, a scripted engine plays the role of the AI, so the replies are predefined.
Everything after that is real: the tools, the saved data, and the exchange-rate API. [long pause]

### Scene 4: Architecture and configuration · 1:39–2:22
Here's the architecture. [pause]
The web interface talks to a small Python server. [pause]
For each message, the server gives the AI engine the instructions, the conversation, and ten
tools. [pause] The engine picks a tool, and my code runs it, either on the local ledger, or by calling
the exchange-rate API. The result goes back to the engine, which writes the reply. [pause]
With a Gemini key, Gemini is the engine. Without one, Demo Mode is used, and the rest of the system stays the same. [long pause]

### Scene 5: System prompt and agent logic · 2:22–3:08

This is the system prompt. It gives the agent its role, a finance agent for a user in
Saudi Arabia, using SAR. [pause]
The rules are simple: never invent numbers, ask when the amount is missing, reply in the
user's language, and never make up an exchange rate. [pause]
The important rules are also checked in code. [pause] Before saving, the code makes sure the
amount came from the user, or from a live conversion. [pause] And the delete tool only *asks*. The real
delete happens after the user presses Confirm, without the AI. [long pause]

### Scene 6: External integration · 3:08–3:44

For the external integration, I used a free, public exchange-rate API. [pause]
It needs no account and no key. Mizan sends a normal HTTPS request, and gets back live rates in JSON,
with the time they were last updated. [pause]
This is the real response from the API. [pause] My client keeps it for one hour, and if the service
can't be reached, the agent says so, instead of guessing a rate. [long pause]

### Scene 7: Dashboard with sample data · 3:44–4:12
This is the dashboard. [pause] The earlier months are sample data, clearly labelled, so the charts
have some history. [pause] Notice the Demo Mode label at the top. [pause]
From here on, the AI's choices and wording are scripted, but every tool call, every saved
transaction, and every exchange rate is real. [long pause]

### Scene 8: Scenario 1, logging the day · 4:12–4:46
Let's try a normal day. [pause] I'll type: "I spent 150 SAR on groceries today." [pause]
The agent calls the record tool. The transaction is saved under Food, Groceries, and the dashboard updates. [pause]
Now in Arabic: "صرفت ٧٥ ريال على البنزين اليوم" — that means "I spent 75 riyals on fuel today." [pause]
The reply is in Arabic, and it's filed under Transportation, Fuel. [long pause]

### Scene 9: Clarification · 4:46–5:05

What if I leave something out? [pause] "I bought coffee today." [pause]
There's no amount, so the agent asks me how much, instead of guessing. [pause]
I'll say "18", and now it's saved. [long pause]

### Scene 10: Live currency conversion · 5:05–5:47
Now the external API. [pause] I'll ask: "How much is 250 USD in riyals?" [pause]
The agent calls the conversion tool, and the tool gets a real, live rate from the API. [pause]
The card shows the rate, when it was updated, and where it came from. [pause]
Next: "I paid 120 USD for an online course today." [pause]
This time it converts first, using the live rate, and then records the amount in riyals,
keeping the original dollars in the description. [long pause]

### Scene 11: Scenario 2, understanding the month · 5:47–6:17
Now some questions. [pause] "How much did I spend this month?" [pause]
The total is calculated by my code from the saved transactions. [pause]
"Show my expenses by category." [pause] And here's the breakdown. [pause]
If I open this section, you can see each step: the demo AI's choice, the tool call, and how long each took. [long pause]

### Scene 12: Unusual spending and monthly report · 6:17–6:45

Let's say I spent a lot more than usual: "I spent 900 SAR on groceries today." [pause]
The receipt shows a warning, because it's much higher than my normal grocery spending. [pause]
"Generate my monthly report." [pause] I get income, spending, savings rate, and the unusual items. [long pause]

### Scene 13: Delete with confirmation · 6:45–7:08

That 900 was a mistake, so I'll ask the agent to delete it. [pause]
It doesn't delete anything yet. It shows the transaction and asks me to confirm. [pause]
Only when I press Confirm is it removed. [long pause]

### Scene 14: Testing · 7:08–7:35
I want to be clear about what is verified. [pause]
Sixty-seven offline unit tests pass, including these demo scenarios. [pause]
The exchange-rate API was tested with real calls. [pause]
The AI replies in this video come from Demo Mode, so the Gemini connection itself was not
tested in this recording. [long pause]

### Scene 15: Challenges and solutions · 7:35–8:04
Some challenges: [pause] the original Gemini model was retired, so I upgraded the SDK. [pause]
Google Sheets and cloud credentials were too heavy for a quick demo, so I switched to a local
ledger and a public API with no key. [pause]
And so the demo can run anywhere, I added Demo Mode, clearly labelled. [long pause]

### Scene 16: Original vs Mizan and closing · 8:04–8:30

From the original open-source project, I kept the idea, the Gemini agent, and the transaction
layout. [pause] I rebuilt the agent and added live currency conversion, questions, reports,
unusual-spending checks, safe deleting, Arabic support and the new design, [pause] under the
original MIT license. [pause] Thanks for watching. [long pause]

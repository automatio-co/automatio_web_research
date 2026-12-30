# Automatio Web Research for ERPNext

Ask a question about a customer, supplier, lead, opportunity, prospect or contact in plain words. An AI agent looks it up on the web, and the answer is added to the record as a comment, with the pages it comes from.

Works with Frappe Framework 15 and 16. Contacts need only the framework, the other records come with ERPNext.

## Use it

1. Open a record and press **Ask Automatio**.
2. Write what you want to know. Example: `Read their website and say in three sentences what they sell and to whom.`
3. Tick the box if the names, website and place of the record may go along with the question.
4. Go on with your work. The answer comes as a comment, and the bell tells you when it is there.

![The question and what is sent with it](docs/ask.png)

![The answer as a comment on the customer](docs/answer.png)

**Automatio Task** lists your own questions with their answers and what each one used.

## Set it up

1. Make an account at https://automatio.ai. It is free to start with 1,000 credits and needs no card. Every question uses credits, paid plans start at $18 a month: https://automatio.ai/pricing
2. Make a key at https://automatio.ai/integrations?tab=api-keys. Tick **Agent runs**, limit it to **Web & SEO** and **Browser**, and give it a spending budget.
3. In your site open **Automatio Settings**, paste the key, save, and press **Check the Key**.

Everyone who may write on one of these records can ask questions with this key. To let fewer people do it, take the right to create an **Automatio Task** away from the role Desk User in the Role Permissions Manager.

## What is sent

Your question. The names, job title, website, industry and place of the record only when you tick the box; the dialog shows the exact text first. Never an email address, a phone number or a note. It goes to automatio.ai and stays in the Automatio account of the key until it is deleted there: https://automatio.ai/privacy

A question is saved before it is sent, and a repeated start carries the same number. So a lost connection does not start or pay a task twice.

The answers come through the scheduler of your site (`bench --site your.site enable-scheduler`).

## Work on it

`tools/bench.sh v16` makes a real ERPNext in a container with this app in it, as the CI does. Then:

```
docker exec bench bench --site test.localhost run-tests --app automatio_web_research
```

Help: support@automatio.ai. Licence: MIT.

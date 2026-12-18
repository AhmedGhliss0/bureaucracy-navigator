# ADR 0011: Hosting under the zero-cost rule

Date: 2026-12-18   Status: proposed   Author: Ahmed Ghliss (drafted with Claude)

## Context

The workspace rule (workspace ADR-0004) is zero spend and no credit card until a German bank
account exists. The demo link must survive the length of a job search. The image needs about
1 GB of model files when it runs the local models, and a Postgres with pgvector.

## Options considered

1. **Hugging Face Space (Docker runtime, free CPU) plus a free managed Postgres with pgvector
   (Neon free tier or equivalent).** Pros: permanent URL, container as built here, no card.
   Cons: a free Space sleeps after inactivity and cold-starts by downloading the models unless
   persistent storage (paid) is used; free Postgres tiers suspend when idle, so the first request
   after a pause is slow.
2. **AWS (ECS Fargate or Lambda) through the platform repository's Terraform.** Pros: the cloud
   story recruiters ask about. Cons: needs an account with a card for anything permanent.
   Chosen only as a time-boxed demo window, applied and destroyed in the same session, once a
   personal account exists.
3. **Render, Fly.io or similar free tiers.** Pros: simple. Cons: card required or sleeping
   instances with credit limits. Rejected.

## Decision

Option 1 for the permanent link, option 2 for the recorded cloud demo. The Dockerfile builds a
non-root image with the `local` extra; the compose `app` profile runs the same image locally.
For the Space, the embedding and reranking providers can be switched to the Cohere trial key
when the cold-start download is too slow, at the cost of a monthly call limit that is fine for
a demo and too small for evaluation runs.

Status stays `proposed` until the Space is live and has been opened from a phone.

## Consequences

Easier: one image for local, Space and cloud demo; secrets are environment variables only.

Harder: the first request after a sleep can take a minute; the demo page should say so. The
corpus must be crawled into the managed database once from a developer machine, since the
Space has no scheduler; a re-crawl is a manual step documented in the runbook.

Revisit when a card exists: a small always-on container (Cloud Run or Fargate) removes the
cold-start problem and the Terraform in the platform repository already describes it.

## Checkpoint questions

1. *Why not bake the models into the image?* The image would pass 1.5 GB; registries and Space
   builds get slow, and a model change means a rebuild. A volume or a one-time download keeps
   the image small and the model a configuration choice.
2. *Why is the demo database crawled from a laptop?* The Space has no cron and the crawler is
   a command, not a service (architecture document). Running it where the allow-list and the
   politeness settings are reviewed is also safer than running it unattended.
3. *What stops the free tiers from billing?* They cannot: the chosen services have no payment
   method on file and stop instead of charging. That is the whole selection criterion.

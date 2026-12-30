---
title: "Forms and storage"
description: "Compare a validated contact action with a guestbook that writes to SQLite."
order: 10
---

Both examples require [the server edition](/docs/handbook/server). Use invented names and messages for these exercises.

## Exercise validation

Visit `/contact` and submit an empty form. The action in `ondemand/src/actions.blood` checks the name, email and message together. Correct one field and submit again. Only the remaining errors should appear.

Use the name Ada, the address `ada@example.com` and a message of at least ten characters. The success response includes the trimmed name. The sample action demonstrates validation and acknowledgement. It has no mail delivery step.

## Compare the two submissions

Disable scripts and submit again. The browser posts the form and receives a rendered page. With scripts enabled the existing contact page requests JSON from `/_actions/contact` and updates the form in place. Both paths use the same field rules.

## Check a database write

Visit `/guestbook`. A valid entry writes a row and returns a 303 redirect. Refresh the resulting page and confirm the message appears once. Invalid input returns a 400 response and preserves the form values.

The schema and seed live under `ondemand/db`. The demo build prepares a local database and copies it into `.bloodstro/content.db`. Use disposable entries because rebuilding can replace that file.

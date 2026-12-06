# Setup

## Before launching

Launch the plugin and approve its one role, `data` (a data plugin). It needs
no key, no account and no settings.

## The index's record

The levels are recorded against your deployment's record for the index: a
referential record of type `index` named `symbol: GPR@gpr`, "Caldara-
Iacoviello Geopolitical Risk Index (GPR)". Until your deployment holds it,
the plugin records nothing, reports the record missing once a day, and its
pages say **Waiting for its record**. Once the record is held, the next
hourly check records every month.

## Settings

In the dashboard's Settings form:

- **Raw responses window** and **past the window**: how long the files read
  are kept in the plugin's storage, ten years by default, and whether they
  are then archived, kept or deleted.
- **Sample data**, on a deployment installed for development only: a
  fictitious index of 36 months, committed with the plugin, in place of the
  publishers' file.

## Its dataset

On the deployment's **Data sources** page (deployment admins):

1. **License** `<instance>:gpr_monthly`. It describes the publishers' terms
   and the citation they ask for (see Terms) and declares no licence of its
   own: set one, with a note saying why. Until it is set, the lake keeps the
   rows and reads every use restrictively.
2. **Entitle** each plugin that reads the index.

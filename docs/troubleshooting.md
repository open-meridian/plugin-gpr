# Troubleshooting

## Waiting for its record

Your deployment holds no record for the index, `symbol: GPR@gpr`, so its
levels wait and nothing is recorded. The plugin reports the record missing
once a day. Once the record is held, the next hourly check records every
month the file states.

## File not read

The file the site served is not one the plugin reads: a Stata release other
than 118 or 119, or a file without its `GPR` column. Connection says which.
Nothing is recorded from it; the plugin reads the file again the next day.

## Not answering

The site could not be reached, or answered with an error. The plugin tries
again at the next hourly check, and Connection shows the last error.

## A month's value changed

The publishers revise the latest months, and sometimes earlier ones. Each
changed month is recorded as a new version of its row; the Datasets page's
**Subjects** counts the revisions since the plugin started.

## A new month appears later than expected

The publishers update the file at the beginning of each month. The plugin
reads it once a day, so a new month can take up to a day to appear after the
file changes.

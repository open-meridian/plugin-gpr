# Pages

Both pages are the data role's, the same on every data plugin, under
**Manage**, for the plugin's admins. Neither shows a level. Each is also a
read tool on the deployment's MCP, answering what the page shows, under the
same names on every data plugin.

## Connection (`read_connection`)

How the plugin reads the publishers' file, and how the last check went:

- the head's status: answering, reading the file, waiting for its record,
  file not read, or not answering;
- **Key:** the mode (Live or Sample data), that no key is needed, the
  **File** (its state, the months it states, when it was last downloaded,
  when it was last modified and its release), and the **Citation** the
  publishers ask for, with the day the file was last downloaded;
- **Limits and use:** one request a day, asking only for a changed file.

## Datasets (`read_datasets`)

What the plugin serves, in tabs, one at a time:

- **Served:** `gpr_monthly` as the catalogue lists it, whether a deployment
  admin has licensed it, rows recorded and wants answered, and the lag
  between the file's last change and the plugin recording it; under it,
  **Subjects**: the index's record, or why its levels wait, with the months
  recorded and the revisions since the plugin started;
- **Wants:** what readers have asked the lake for, and how each was
  answered;
- **Terms:** the publishers' terms and citation, as the dataset declares
  them.

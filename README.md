This repo contains all custom html, css, scripts for derinaharvey.com

## Past events archive

[`data/events.json`](data/events.json) is the permanent past-show archive served
by GitHub Pages. To add recent shows from BandsInTown, run (Python 3.9+,
no extra dependencies):

```sh
python3 tools/update-events.py
```

The updater requests the last 30 calendar days, ending yesterday in UTC.
It adds only events within that range whose IDs are not already archived,
including deduplication within the API response. Existing records are preserved;
new records contain only `datetime`, `id`, and the existing venue fields.
When events are added, the archive is sorted newest first. No additions means
no file rewrite. API or validation failures exit unsuccessfully without changing
the archive.

Override the lookback or use a specific past end date:

```sh
python3 tools/update-events.py --days 13 --end-date 2026-12-12
```

BandsInTown currently limits past-event availability to the last 12 months;
this script cannot recover older shows that are no longer available.

The [Update past events workflow](.github/workflows/update-events.yml) runs daily
at 12:17 UTC and can also be run from GitHub's Actions tab. It commits additions
to `main` and explicitly requests a Pages rebuild, since pushes made with
`GITHUB_TOKEN` do not automatically trigger Pages builds.
The rebuild is also requested when there are no additions, allowing a rerun to
recover a failed build request without needing another new event.
Repository settings must allow the workflow to write repository contents and Pages; branch rules
must permit its push to `main`. The 30-day overlap recovers missed runs without
adding duplicate IDs. Workflow failures are reported in GitHub Actions.
GitHub may disable scheduled workflows in public repositories after 60 days
without repository activity; re-enable the workflow in Actions if needed.

Run the updater tests:

```sh
python3 -m unittest discover -s tools -p 'test_update_events.py'
```
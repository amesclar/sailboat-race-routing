# Test data, in one place (SCRUM-1073)

The data a manual round or an automated test loads into a stack. One folder, one manifest, one
command.

```
fixtures/data/manifest.json   every set, what it is, and which ticket it serves
fixtures/data/courses/        GPX courses a tester imports into the page
fixtures/data/plans/          plan requests a loader posts to the API
fixtures/data/boats/          boat and polar snapshots
```

The folder is empty of data until a case needs it. The manifest already lists the data the
repository holds elsewhere, so nothing is copied:

- `fixtures/weather/` holds the recorded conditions. `fixtures/weather/index.json` stays the
  recordings' own manifest, because `RecordedSource` reads it.
- `apps/api/app/data/depth/` holds the depth charts. A set names the chart that covers its water.

## The one command

```
./dev data list              # every set: id, kind, ticket and the label the app shows
./dev data check             # fail if a listed file is missing, or a data file is unlisted
./dev data paths <id>        # the files a set is made of
./dev data load <id>         # load it, or stop if it is already there
```

`load` refuses to load a set twice. It stops with a message and a non-zero exit, so a second run
cannot copy a plan over the one a tester was reading.

## Adding a case

1. Put the file in the folder for its kind.
2. Add one entry to `manifest.json` with an `id`, a `kind`, the `label` the app shows for it, the
   `files`, the `tickets` it serves and a `proves` line saying what a tester sees if it is right.
3. Run `./dev data check`.
4. Name the set in the step that needs it, in `docs/manual-checks.md`, and attach a copy to the
   ticket if a tester has to download it from there. The copy in this folder is the live one.

A plan entry also carries the `leg_id` it saves under, its `name` and the API `request` body. A
course entry is imported by hand: the page parses a GPX in the browser and the file never leaves
it, so `load` prints only the full path to choose rather than posting anything. A polar file entry is
picked by hand in the polar import form, so `load` prints its full path too.

# The GPX land check (SCRUM-1394)

A local command line tool that checks GPX marks against the shipped GLOBE v1.0 1 km land/sea grid
and can move the marks it finds on land to water. It is a script, not a hosted service: run it from
the repository with its shipped grid, `apps/api/app/data/land_mask_1km.bin.z`, read through
`apps/api/app/land_mask.py` (see `apps/api/app/data/README.md` for the grid's provenance).

```sh
python3 scripts/gpx-land-check.py fixtures/data/courses/round-the-county-2026/*.gpx
python3 scripts/gpx-land-check.py --fix fixtures/data/courses/round-the-county-2026/day-1-short.gpx
python3 scripts/gpx-land-check.py --fix --out /tmp/fixed fixtures/data/courses/round-the-county-2026/day-1-short.gpx
```

## Check mode

One run takes any number of paths and glob patterns. Every `wpt`, `rtept` and `trkpt` in the file
is a mark. Check mode prints a summary for each file: its name, the mark count, the marks on land
and `PASS` or `FAIL`. For each mark on land it prints the mark's name, its element kind, the
latitude and longitude, and the grid source. The exit code is 0 only when every file passes; a
mark on land, a file that cannot be read or a pattern with no match makes it 1.

## Fix mode

With `--fix`, each mark the grid calls land is moved to the centre of the nearest cell that the
grid calls water in that cell and in all 8 neighbouring cells, so the mark does not sit on the
shoreline. The search widens outwards up to 60 cells (about 60 km) from the mark. The tool prints
the summary before the move, then writes a new GPX file named `<name>.fixed.gpx` beside the input,
or into the folder named by `--out`. It never writes to the input file. It prints the summary of
the written file and, for each moved mark, the old position, the new position and the distance
moved in metres. The exit code is 1 when any file cannot be read, when no water cell is found, or
when a written file still has a mark on land.

All other GPX content stays as it was: the metadata, waypoint names and descriptions, extension
elements and their namespace prefixes, tracks, route points and their child elements. Only the
`lat` and `lon` attributes of the moved marks change.

## Limits

The result is a coarse-grid estimate, not a chart decision. One grid cell is about 1 km, and a cell
that touches the coast counts as land, so a move can be a kilometre or more from the shore. Open
each fixed file in the app to check the rounding side and the route, then accept the move or edit
it. The tool does not change the source file in place.

## Tests

`scripts/tests/test_gpx_land_check.py` holds a passing file, a file with a mark on land, `--fix`
moving a mark to water, the multi-file summary, the output file keeping all tags, and the failure
cases against the shipped grid.

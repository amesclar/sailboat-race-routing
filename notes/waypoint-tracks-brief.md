# context
As a sailboat race planner I would like to upload a set of waypoints in GPX format into sailboat-race-routing application so that the application can connect them showing a track reflecting the race course / nominal track. Once visible in the app I wouold like to move, delete, add waypoints and have the app update the track. Editing may involve spliting tracks and deleting tracks.

# role
As an experienced developer I would like you interpret the user case above

# intergation
Feel free to ask me up to five clarification questions one at a time. 

# task
Based on your development experience;
1. capture this information, the questions with their answers into an md document that can be attached to a ticket
2. create an epic as a parent for execution tickets - system=sailboat-race-routing
3. attach this document and your findings document to the epic for historical purposes
4. review scrum-672 child tickets and identify any that should be moved to the new epic
5. translate the user scenario into execution tickets sized 5 story points or less and spikes as needed

# reference from earlier chat working session
Suggested work items for seeing/editing waypoints (not filed — say which to create)

Course drawer — Story, 3: move CoursePanel into a persistent Course tab in the Panels drawer, so marks can be viewed and edited without the planning modal. This is the precondition if the modal is dropped.

Select a mark to edit in place — Story, 5: clicking a marker opens a popover with name, latitude, longitude, rounding side and Delete; dragging still moves it; Escape closes. The browser-only interaction that makes the map usable without a table.

Keep the list and map in step — Task, 2: hovering or selecting a row highlights its marker and pans the chart to it; selecting a marker scrolls the list. The list is already drawn bottom-left, just not connected.

Insert and reorder marks — Story, 3: insert between two legs, move a mark up or down, and renumber WP01..WPn together with the map and exports.

Undo the last course edit — Task, 2: one-step undo for add, move, delete and coordinate typing, so a stray map click is recoverable.

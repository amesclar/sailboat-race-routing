// The race card (SCRUM-997): the event and its one leg, which the course is drawn on.

/** The row a race is saved from: its name, the day and the leg's name. */
export type RaceForm = { name: string; date: string; leg: string };

export function RaceCard({
  form,
  busy,
  onChange,
  onCreate,
}: {
  form: RaceForm;
  busy: boolean;
  onChange: (form: RaceForm) => void;
  onCreate: () => void;
}) {
  return (
    <form
      className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
      aria-label="Race"
      onSubmit={(event) => {
        event.preventDefault();
        onCreate();
      }}
    >
      <h2 className="my-[0.83em] text-2xl font-bold">Race</h2>
      <p className="m-0 max-w-[60ch] text-sm text-muted">
        One leg to plan. The course is drawn below.
      </p>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(7.5rem,1fr))] gap-3">
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Race
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            value={form.name}
            onChange={(event) => onChange({ ...form, name: event.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Date
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            type="date"
            value={form.date}
            onChange={(event) => onChange({ ...form, date: event.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
          Leg
          <input
            className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
            value={form.leg}
            onChange={(event) => onChange({ ...form, leg: event.target.value })}
          />
        </label>
      </div>
      <button
        type="submit"
        className="cursor-pointer self-start rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
        disabled={busy}
        data-testid="create-race"
      >
        Save the race
      </button>
    </form>
  );
}

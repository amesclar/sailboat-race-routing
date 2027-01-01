"""The crossover table and sail choice: which sail a leg flies, and why.

Split out of the fixed-track evaluator (SCRUM-1515) so the table, the inventory check and the
change-margin decision read on their own. The evaluator, the router and the route course all use
this one table, so a fixed-track leg and a routed leg cannot name different sails for the same wind.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class SailRule:
    """One band of the crossover table: which sail to carry, and what it does to the polar speed.

    The bands are inclusive at both ends and the table is read in order, so where two rules touch —
    a leg at exactly 120° — the first one in the table wins. `factor` scales the polar's boatspeed:
    a kite that adds a knot on a reach carries a factor above one, a pinching jib below.
    """

    sail: str
    twa_min: float
    twa_max: float
    tws_min: float
    tws_max: float
    factor: float

    def __post_init__(self) -> None:
        """Refuse a band that cannot match, or a factor that would not scale a speed."""
        if not self.sail:
            raise ValueError("a crossover rule needs a sail")
        for name, value in (
            ("TWA minimum", self.twa_min),
            ("TWA maximum", self.twa_max),
            ("TWS minimum", self.tws_min),
            ("TWS maximum", self.tws_max),
            ("factor", self.factor),
        ):
            if not math.isfinite(value):
                raise ValueError(f"the {name} of {self.sail} is not a finite number")
        if not 0 <= self.twa_min <= self.twa_max <= 180:
            raise ValueError(
                f"{self.sail}: TWA band {self.twa_min}–{self.twa_max} is not inside 0–180°"
            )
        if not 0 <= self.tws_min <= self.tws_max:
            raise ValueError(f"{self.sail}: TWS band {self.tws_min}–{self.tws_max} is not ordered")
        if self.factor <= 0:
            raise ValueError(f"{self.sail}: factor {self.factor} must be positive")

    def covers(self, twa_deg: float, tws_knots: float) -> bool:
        """Whether this rule's bands include the given angle and wind speed."""
        return self.twa_min <= twa_deg <= self.twa_max and self.tws_min <= tws_knots <= self.tws_max


# The name the inventory gives the main; a leg's plan reads 'Main + Genoa 1' from it (SCRUM-867).
MAIN_SAIL = "Mainsail"

# A starting crossover table for the J/120's inventory. It is not fitted to anything: the factors
# are the order sails usually beat each other in — a light kite carries the biggest gain on a run,
# a heavy one the smallest. Every name here is a sail the class carries, because a plan must never
# recommend a sail the boat does not have (SCRUM-632). The 0–52° band names the main in this table
# because the table is about the class; `default_rules_for` relabels it to the largest headsail the
# boat actually carries, since a crew flies a headsail with the main upwind (SCRUM-867). The "this
# leg needs a tack" warning comes from the evaluator's upwind-edge check, not from a sail's name.
DEFAULT_RULES: tuple[SailRule, ...] = (
    SailRule("Mainsail", 0.0, 52.0, 0.0, 60.0, 0.98),
    SailRule("Genoa 4", 52.0, 65.0, 0.0, 60.0, 0.97),
    SailRule("Genoa 3", 65.0, 80.0, 0.0, 60.0, 1.00),
    SailRule("Genoa 2", 80.0, 100.0, 0.0, 18.0, 1.00),
    SailRule("Genoa 3", 80.0, 100.0, 18.0, 60.0, 1.00),
    SailRule("Genoa 1", 100.0, 120.0, 0.0, 60.0, 1.00),
    SailRule("Spinnaker light", 120.0, 180.0, 0.0, 14.0, 1.06),
    SailRule("Spinnaker medium", 120.0, 180.0, 14.0, 20.0, 1.04),
    SailRule("Spinnaker heavy", 120.0, 180.0, 20.0, 60.0, 1.02),
)


def _quoted(names: Sequence[str]) -> str:
    """Render sail names for a message: `'Genoa 1', 'Kite'`."""
    return ", ".join(f"'{name}'" for name in names)


def carried_rules(
    rules: Sequence[SailRule], inventory: Sequence[str] | None
) -> tuple[SailRule, ...]:
    """The table's rules naming a sail the boat carries, in the table's order (SCRUM-976).

    Empty when the boat's inventory names none of the table's sails, which is a boat whose locker
    the table cannot describe: the plan still has to sail, so the caller flies the table's own
    choice and says the sail is not on board rather than refusing the route.
    """
    if inventory is None:
        return tuple(rules)
    carried = {name.strip().casefold() for name in inventory if name.strip()}
    return tuple(rule for rule in rules if rule.sail.strip().casefold() in carried)


def _band_gap(rule: SailRule, tws_knots: float) -> float:
    """How far a sail's wind band is from this wind: 0 inside it, the distance in knots outside."""
    if rule.tws_min <= tws_knots <= rule.tws_max:
        return 0.0
    return min(abs(tws_knots - rule.tws_min), abs(tws_knots - rule.tws_max))


def rules_for_inventory(
    rules: Sequence[SailRule],
    sails: Sequence[str],
    *,
    require_all: bool = False,
) -> tuple[SailRule, ...]:
    """The rules that apply to a boat's inventory, or a refusal naming what it does not carry.

    `require_all` refuses a table that names a sail the boat lacks. Since SCRUM-976 no plan
    refuses for a missing sail: the plan flies the nearest sail the boat carries and says so, so
    the routes that plan for a boat do not ask for this refusal. The function stays for the
    callers that describe why a table does not fit a boat, such as the import preview.

    The starting table is a statement about the class, so `default_rules_for` keeps it whole and
    lets the evaluator choose among the sails the boat carries (SCRUM-976).

    Names are compared after trimming and casefolding: a crew types `Genoa 3` and a certificate
    says `GENOA 3`, and neither spelling should decide whether a boat can plan. Only names are
    compared; a code zero listed as a spinnaker is a different sail to this function.
    """
    inventory = tuple(name.strip() for name in sails if name.strip())
    if not inventory:
        raise ValueError("the boat carries no sails, so no crossover rule can apply")
    carried = {name.casefold() for name in inventory}
    kept: list[SailRule] = []
    missing: list[str] = []
    for rule in rules:
        if rule.sail.strip().casefold() in carried:
            kept.append(rule)
        elif rule.sail not in missing:
            missing.append(rule.sail)
    if missing and (require_all or not kept):
        raise ValueError(
            f"the crossover table names {_quoted(missing)}, which the boat does not carry; "
            f"its inventory is {', '.join(inventory)}"
        )
    return tuple(kept)


def sail_plan(sail: str) -> str:
    """The plan a sail's name stands for: `Main + Genoa 1`, or the main alone (SCRUM-867).

    The main is up on every leg, so the schedule displays it rather than repeating it as a rule.
    One string, written once here, so the screen, the CSV, the GPX and both PDF tables cannot
    disagree about what a leg flies.
    """
    name = sail.strip()
    if name.casefold() == MAIN_SAIL.casefold() or name.casefold() == "main":
        return "Main"
    return f"Main + {name}"


def headsail_for(rules: Sequence[SailRule]) -> str | None:
    """The largest headsail in a table: the one whose band starts farthest aft (SCRUM-867).

    Standard numbering makes sail 1 the biggest, and the table already orders the headsails by the
    angle their band starts at, so "largest" needs no new data. A kite is not a headsail: a run's
    plan names it as `Main + Spinnaker light` from its own band, and it must never be carried
    upwind. Bands that reach 180° are the kites and mark where the headsails stop, so the largest
    headsail is the one whose band starts latest below that line — the smallest headsail's, if the
    boat carries just one.
    """
    kites = [rule.twa_min for rule in rules if rule.twa_max >= 180.0]
    upwind_limit = min(kites) if kites else math.inf
    heads = [
        rule
        for rule in rules
        if rule.sail.strip().casefold() != MAIN_SAIL.casefold() and rule.twa_min < upwind_limit
    ]
    return max(heads, key=lambda rule: rule.twa_min).sail if heads else None


def default_rules_for(sails: Sequence[str]) -> tuple[SailRule, ...]:
    """The whole class table, each leg naming the main with what the boat flies (SCRUM-976).

    The table is not trimmed to the boat's sails any more. Trimming it left a boat with no heavy
    kite with no rule above 20 kt on a run, so the plan refused a leg the crew could still sail —
    slowly, and knowing it. The table stays whole, the evaluator flies the nearest sail the boat
    carries, and the leg says which sail the conditions called for and which one it flew.

    The class table's 0–52° band names the main alone because it is a table about the class. A boat
    the crew named its sails for gets the band relabelled to the largest headsail it carries, so an
    upwind leg reads `Main + Genoa 1`; a boat carrying no headsail keeps the main alone there.
    """
    if not any(name.strip() for name in sails):
        # A boat with no sails at all is not a sail the table lacks: there is nothing to fly.
        raise ValueError("the boat carries no sails, so no crossover rule can apply")
    headsail = headsail_for(carried_rules(DEFAULT_RULES, sails))
    if headsail is None:
        return DEFAULT_RULES
    return tuple(
        replace(rule, sail=headsail)
        if rule.sail.strip().casefold() == MAIN_SAIL.casefold()
        else rule
        for rule in DEFAULT_RULES
    )


def nearest_sail(rules: Sequence[SailRule], twa_deg: float, tws_knots: float) -> SailRule | None:
    """The rule closest to these conditions when none covers them (SCRUM-976).

    A boat that carries none of the rules covering the conditions still sails: the nearest one
    is the best the locker can say, and the leg warns that the wind is past that sail's range.
    The angle is respected first — a kite is never carried upwind — then the wind band.
    """
    if not rules:
        return None
    same_angle = [rule for rule in rules if rule.twa_min <= twa_deg <= rule.twa_max]
    pool = same_angle or list(rules)
    return min(pool, key=lambda rule: (_band_gap(rule, tws_knots), -rule.factor))


def called_for_sail(rules: Sequence[SailRule], twa_deg: float, tws_knots: float) -> SailRule | None:
    """The sail the conditions call for: the best rule whose band holds them (SCRUM-976)."""
    covering = [rule for rule in rules if rule.covers(twa_deg, tws_knots)]
    return max(covering, key=lambda rule: rule.factor) if covering else None


def sail_warnings(
    index: int,
    from_name: str,
    to_name: str,
    chosen: SailRule,
    called_for: SailRule | None,
    tws_knots: float,
    inventory: Sequence[str] | None,
) -> tuple[str, ...]:
    """What the leg says when it flies a sail the boat lacks, or one past its design (SCRUM-976).

    Two sentences, each about a different risk. The first names both sails when the conditions
    called for one the boat does not carry, so a crew reads why the leg is slower than the class
    table's best. The second says the wind is past the sail's own band, which is the risk the
    crew accepted when it asked for a plan its inventory does not cover (SCRUM-976).
    """
    where = f"leg {index} ({from_name} -> {to_name}):"
    sentences: list[str] = []
    carried = None if inventory is None else {name.strip().casefold() for name in inventory}
    if carried is not None:
        if called_for is not None and called_for.sail.casefold() not in carried:
            # The conditions asked for a sail the boat lacks. The leg names both when it flies
            # another one, and names the missing sail alone when it is all the boat can sail.
            if called_for.sail.casefold() != chosen.sail.casefold():
                sentences.append(
                    f"{where} this leg flies {chosen.sail} instead of {called_for.sail}, "
                    "which is not in the boat's inventory"
                )
            else:
                sentences.append(
                    f"{where} this leg flies {chosen.sail}, which is not in the boat's inventory"
                )
        elif chosen.sail.casefold() not in carried:
            sentences.append(
                f"{where} this leg flies {chosen.sail}, which is not in the boat's inventory"
            )
    if tws_knots > chosen.tws_max:
        sentences.append(
            f"{where} the wind is {tws_knots:.0f} kt, past the {chosen.tws_max:g} kt design "
            f"range of {chosen.sail}"
        )
    return tuple(sentences)


def preferred_sail(
    rules: Sequence[SailRule],
    twa_deg: float,
    tws_knots: float,
    inventory: Sequence[str] | None = None,
) -> SailRule | None:
    """The sail the conditions call for among the ones the boat carries, or None if none covers.

    Shared by the leg's own choice and by the step-by-step walk (SCRUM-1104), so a leg's start and
    a mid-leg step cannot disagree about which sail is best for the same wind.
    """
    covering = [rule for rule in rules if rule.covers(twa_deg, tws_knots)]
    if not covering:
        return None
    on_board = carried_rules(rules, inventory)
    usable = [rule for rule in covering if rule in on_board]
    if usable:
        return max(usable, key=lambda rule: rule.factor)
    return nearest_sail(on_board, twa_deg, tws_knots) or max(covering, key=lambda rule: rule.factor)


def choose_sail(
    rules: Sequence[SailRule],
    twa_deg: float,
    tws_knots: float,
    in_force: SailRule | None,
    change_margin: float,
    leg: int,
    inventory: Sequence[str] | None = None,
) -> SailRule:
    """The sail for one leg, keeping the one in force unless a better one earns the change.

    Public because the router chooses a sail per leg as well (SCRUM-644): one table and one
    change penalty, so a routed leg and a fixed-track leg cannot name different sails for the
    same wind.

    With `inventory`, only the sails the boat carries are chosen (SCRUM-976). A leg the boat has
    no sail for takes the nearest one it does carry rather than refusing the plan; a boat whose
    inventory names none of the table's sails keeps the table's own choice, and its leg warns.
    """
    covering = [rule for rule in rules if rule.covers(twa_deg, tws_knots)]
    if not covering:
        raise ValueError(
            f"leg {leg}: no crossover rule covers {twa_deg:.1f}° TWA in {tws_knots:.1f} kn, "
            "so the leg has no sail"
        )
    best = preferred_sail(rules, twa_deg, tws_knots, inventory)
    if best is None:  # pragma: no cover - the covering list above is empty in that case
        raise ValueError(f"leg {leg}: no crossover rule covers the conditions")
    if in_force is None:
        return best
    current = next((rule for rule in covering if rule.sail == in_force.sail), None)
    if current is None:
        # The sail in force is outside its own band here; carrying it would be a mistake, so the
        # margin does not apply — there is nothing to compare it with.
        return best
    return best if best.factor > current.factor + change_margin else current

# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the terms of a study
"""Read what a study froze for the programs that take the acts of its cycle.

Most of what an admission has to state follows from the cycle: who acted, in which order, with
which software, and what the experiment says about the results. What does not follow, and what
nobody may decide after the run, stands in one document that the freeze cites as its record: which
installed experiment answers for the results and where they lie, for what they may be used, what a
claim may be about, who produced the software, and which release decides about the evidence.

Examples
--------
>>> parse_study_terms(b"{}")
Traceback (most recent call last):
...
probantia.events.EventError: missing_field: terms lacks schema_id
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal

from probantia._closed_object import Members, digest, matching
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.event_json import OPAQUE_NAME
from probantia.events import EventError

__all__ = ["Anchor", "Producer", "StudyTerms", "Use", "parse_study_terms"]

#: The name of the form of the terms.
STUDY_TERMS_SCHEMA_ID = "probantia.study_terms.v1"
#: The most bytes that the terms may have.
MAX_TERMS_BYTES = 65_536
type Reference = Literal["simulator", "physical"]
type Tier = Literal["isolated_internal_anchor", "external_independent"]

#: One line of printable text: at most 200 characters, neither the first nor the last a space.
_TEXT = re.compile(r"(?=[^ ])[^\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]{1,200}(?<=[^ ])")
_DISTRIBUTION = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?")
_VERSION = re.compile(r"[0-9][0-9a-z.!+-]{0,63}")
_COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


@dataclass(frozen=True, slots=True)
class Use:
    """For what the results may be used, in the words of a rights grant."""

    derivative_scope: str
    permitted_use: str
    audience: str
    purpose: str


@dataclass(frozen=True, slots=True)
class Producer:
    """The distribution, the version and the commit of the software that made the results."""

    distribution: str
    version: str
    commit_sha: str


@dataclass(frozen=True, slots=True)
class Anchor:
    """Whose time stamp proves when the forecasts were registered.

    Attributes
    ----------
    tier : Tier
        ``external_independent`` for an authority outside the organisation, and
        ``isolated_internal_anchor`` for one inside it on a host that the author cannot write to.
    roots_sha256 : str
        The digest of the file with the certificates that are trusted for it, in PEM.
    """

    tier: Tier
    roots_sha256: str


@dataclass(frozen=True, slots=True)
class StudyTerms:
    """What a study froze for the programs of its cycle.

    Attributes
    ----------
    experiment : str
        The name of the installed experiment that answers for the results.
    plan_sha256 : str
        The digest of the last freeze that the experiment declares, which is its plan.
    results : str
        The folder of the results in the output of the run, ``.`` for all of it.
    metric : str
        What the verdict of the domain measures, in one line.
    reference : Reference
        What a claim may be about: a named simulator or a measured system.
    use : Use
        For what the results may be used.
    producer : Producer
        Who produced the software of the study.
    gate : Producer
        The release whose programs decide about the evidence of the study.
    anchor : Anchor | None
        Who stamps the registered forecasts, or nothing when the clock of the recorder is all.
    """

    experiment: str
    plan_sha256: str
    results: str
    metric: str
    reference: Reference
    use: Use
    producer: Producer
    gate: Producer
    anchor: Anchor | None


def _text(value: JsonValue, where: str) -> str:
    return matching(value, where, _TEXT)


def _folder(value: JsonValue, where: str) -> str:
    """Return a path to a folder that stays below the one it starts from."""
    text = _text(value, where)
    plain = PurePosixPath(text)
    if str(plain) != text or plain.is_absolute() or ".." in plain.parts:
        raise EventError("invalid_value", f"{where} leads to no folder of the output")
    return text


def _use(value: JsonValue, where: str) -> Use:
    entry = Members(value, where)
    use = Use(
        derivative_scope=entry.part("derivative_scope", _text),
        permitted_use=entry.part("permitted_use", _text),
        audience=entry.part("audience", _text),
        purpose=entry.part("purpose", _text),
    )
    entry.close()
    return use


def _producer(value: JsonValue, where: str) -> Producer:
    entry = Members(value, where)
    producer = Producer(
        distribution=entry.part("distribution", lambda one, at: matching(one, at, _DISTRIBUTION)),
        version=entry.part("version", lambda one, at: matching(one, at, _VERSION)),
        commit_sha=entry.part("commit_sha", lambda one, at: matching(one, at, _COMMIT)),
    )
    entry.close()
    return producer


def _anchor(value: JsonValue, where: str) -> Anchor:
    entry = Members(value, where)
    anchor = Anchor(
        tier=entry.choice("tier", ("isolated_internal_anchor", "external_independent")),
        roots_sha256=entry.part("roots_sha256", digest),
    )
    entry.close()
    return anchor


def parse_study_terms(data: bytes) -> StudyTerms:
    """Read the terms of a study.

    Parameters
    ----------
    data : bytes
        One JSON object with at most 64 KiB, in any layout.

    Returns
    -------
    StudyTerms
        The terms as the document states them.

    Raises
    ------
    EventError
        When the document has not the strict form, and ``wrong_schema`` when it is another one.
    """
    try:
        value = parse_strict(data, max_bytes=MAX_TERMS_BYTES)
    except StrictJsonError as error:
        raise EventError(error.code, error.detail) from None
    entry = Members(value, "terms")
    if entry.part("schema_id", lambda member, _: member) != STUDY_TERMS_SCHEMA_ID:
        raise EventError("wrong_schema", f"terms.schema_id is not {STUDY_TERMS_SCHEMA_ID}")
    terms = StudyTerms(
        experiment=entry.part("experiment", lambda one, at: matching(one, at, OPAQUE_NAME)),
        plan_sha256=entry.part("plan_sha256", digest),
        results=entry.part("results", _folder),
        metric=entry.part("metric", _text),
        reference=entry.choice("reference", ("simulator", "physical")),
        use=entry.part("use", _use),
        producer=entry.part("producer", _producer),
        gate=entry.part("gate", _producer),
        anchor=entry.maybe("anchor", _anchor),
    )
    entry.close()
    return terms

from datetime import date, time

import pytest

from techpourtoutes.utils.open_houses import OpenHouse, parse_open_houses

URL = "https://www.isrp.fr/isrp-jpo/"


@pytest.mark.parametrize(
    "label,expected",
    [
        (
            "le 18/11/2026 de 13h30 à 17h30",
            OpenHouse(date(2026, 11, 18), date(2026, 11, 18), time(13, 30), time(17, 30)),
        ),
        (
            "le 03/04/2027",
            OpenHouse(date(2027, 4, 3), date(2027, 4, 3)),
        ),
        (
            f"le 05/12/2026 voir {URL}",
            OpenHouse(date(2026, 12, 5), date(2026, 12, 5), url=URL),
        ),
        (
            f"le 26/01/2027 de 08h00 à 17h00 ('Journée du lycéen' (campus), en ligne) voir {URL}",
            OpenHouse(
                date(2027, 1, 26),
                date(2027, 1, 26),
                time(8),
                time(17),
                url=URL,
                remark="'Journée du lycéen' (campus), en ligne",
            ),
        ),
        (
            "le 25/11/2026, en virtuel (sur inscription)",
            OpenHouse(
                date(2026, 11, 25),
                date(2026, 11, 25),
                online=True,
                needs_registration=True,
                remark="sur inscription",
            ),
        ),
        (
            "le 20/03/2027 de 10h00 à 14h00 en virtuel",
            OpenHouse(date(2027, 3, 20), date(2027, 3, 20), time(10), time(14), online=True),
        ),
        (
            "du 13/03/2027 au 14/03/2027 de 09h00 à 17h00",
            OpenHouse(date(2027, 3, 13), date(2027, 3, 14), time(9), time(17)),
        ),
    ],
)
def test_parse_open_houses_reads_each_onisep_format(label, expected):
    assert parse_open_houses(label) == [expected]


def test_parse_open_houses_reads_every_slot():
    label = "le 01/07/2026 de 09h00 à 17h00 | le 22/07/2026 de 09h00 à 17h00"

    assert [open_house.start_date for open_house in parse_open_houses(label)] == [
        date(2026, 7, 1),
        date(2026, 7, 22),
    ]


def test_parse_open_houses_merges_consecutive_days_into_one():
    label = "le 30/01/2027 de 09h00 à 17h00 | le 31/01/2027 de 09h00 à 17h00 | le 05/02/2027"

    assert parse_open_houses(label) == [
        OpenHouse(date(2027, 1, 30), date(2027, 1, 31), time(9), time(17)),
        OpenHouse(date(2027, 2, 5), date(2027, 2, 5)),
    ]


def test_parse_open_houses_keeps_consecutive_days_apart_when_their_hours_differ():
    label = "le 30/01/2027 de 09h00 à 12h00 | le 31/01/2027 de 14h00 à 17h00"

    assert len(parse_open_houses(label)) == 2


def test_parse_open_houses_merges_slots_of_the_same_day_into_one():
    label = (
        "le 10/02/2027 de 14h00 à 17h00 (après-midi) voir https://lycee.fr/jpo"
        f" | le 10/02/2027 de 09h00 à 12h00 (matin) voir {URL}"
    )

    assert parse_open_houses(label) == [
        OpenHouse(
            date(2027, 2, 10),
            date(2027, 2, 10),
            time(9),
            time(17),
            url=URL,
            remark="matin ; après-midi",
        )
    ]


def test_parse_open_houses_drops_the_hours_of_a_day_when_one_slot_has_none():
    label = "le 10/02/2027 | le 10/02/2027 de 09h00 à 12h00"

    assert parse_open_houses(label) == [OpenHouse(date(2027, 2, 10), date(2027, 2, 10))]


@pytest.mark.parametrize(
    "remark,needs_registration",
    [
        ("sur inscription", True),
        ("Inscription obligatoire sur le site", True),
        ("inscription préalable conseillée sur le site web de l'école", False),
        ("il est recommandé de s'inscrire", False),
        ("sans inscription", False),
        ("pas d'inscription préalable", False),
        ("inscription non obligatoire", False),
        ("inscription en ligne possible", False),
        ("visite du campus", False),
    ],
)
def test_parse_open_houses_needs_registration_only_when_the_remark_requires_it(
    remark, needs_registration
):
    [open_house] = parse_open_houses(f"le 10/02/2027 ({remark})")

    assert open_house.needs_registration is needs_registration


def test_parse_open_houses_skips_an_unreadable_slot_only():
    label = "tous les mercredis | le 03/04/2027"

    assert parse_open_houses(label) == [OpenHouse(date(2027, 4, 3), date(2027, 4, 3))]


@pytest.mark.parametrize(
    "slot",
    [
        "le 31/02/2027",
        "le 10/02/2027 de 09h00 à 24h00",
        "le 10/02/2027 de 14h00 à 12h00",
        "du 10/02/2027 au 08/02/2027",
    ],
    ids=["impossible date", "impossible time", "closes before it opens", "ends before it starts"],
)
def test_parse_open_houses_skips_an_impossible_slot_only(slot):
    label = f"{slot} | le 03/04/2027"

    assert parse_open_houses(label) == [OpenHouse(date(2027, 4, 3), date(2027, 4, 3))]


def test_parse_open_houses_drops_a_broken_link():
    label = "le 03/04/2027 voir https://lycee.bhttps://lycee.briace.com/portes-ouvertes/"

    assert parse_open_houses(label) == [OpenHouse(date(2027, 4, 3), date(2027, 4, 3))]


def test_parse_open_houses_reads_nothing_from_a_blank_label():
    assert parse_open_houses("") == []

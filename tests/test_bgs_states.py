"""Checks the BGS States cell text built from EDSM faction/station data."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from bgs_states import format_bgs_states, merge_spansh_stations


def faction(name, active=(), pending=(), recovering=()):
    return {'name': name,
            'activeStates': [{'state': s} for s in active],
            'pendingStates': [{'state': s} for s in pending],
            'recoveringStates': [{'state': s} for s in recovering]}


def system(controller, *factions):
    return {'controllingFaction': {'name': controller}, 'factions': list(factions)}


def station(faction_name, type_='Coriolis Starport', economy='Industrial', market=True, second=None, name='Port'):
    return {'name': name, 'type': type_, 'economy': economy, 'secondEconomy': second, 'haveMarket': market,
            'controllingFaction': {'name': faction_name}}


def test_first_slot_and_pending():
    data = system('A', faction('A', active=['Boom'], pending=['Expansion'], recovering=['Infrastructure Failure']))
    assert format_bgs_states(data) == 'Boom | Pending: Expansion'


def test_non_first_slot_states_go_under_other():
    data = system('A', faction('A', active=['Election', 'Civil unrest']))
    assert format_bgs_states(data) == 'None | Other: Election, Civil unrest'


def test_civil_liberty_is_first_slot():
    data = system('A', faction('A', active=['Civil liberty', 'Boom', 'Expansion']))
    assert format_bgs_states(data) == 'Civil Liberty, Boom, Expansion'


def test_recovering_states_are_ignored():
    data = system('A', faction('A', recovering=['Public Holiday']))
    assert format_bgs_states(data) == 'None'


def test_secondary_faction_ignored_without_a_good_port():
    data = system('A', faction('A', active=['Expansion']), faction('B', active=['Boom']))
    assert format_bgs_states(data) == 'Expansion'
    assert format_bgs_states(data, [station('B', type_='Outpost')]) == 'Expansion'
    assert format_bgs_states(data, [station('B', economy='Agriculture')]) == 'Expansion'
    assert format_bgs_states(data, [station('B', market=False)]) == 'Expansion'


def test_secondary_faction_shown_when_it_owns_a_good_port():
    data = system('A', faction('A', active=['Expansion']), faction('B', active=['Boom', 'Election']))
    for economy in ('Industrial', 'Refinery', 'High Tech', 'Tourism'):
        assert format_bgs_states(data, [station('B', economy=economy)]) == 'Expansion | 2nd: Boom'
    assert format_bgs_states(data, [station('B', economy='Agriculture', second='Tourism')]) == 'Expansion | 2nd: Boom'


def test_controlling_factions_own_port_is_not_repeated():
    data = system('A', faction('A', active=['Boom']))
    assert format_bgs_states(data, [station('A')]) == 'Boom'


def test_nothing_to_say_returns_none():
    assert format_bgs_states([]) is None
    assert format_bgs_states({}) is None
    assert format_bgs_states({'controllingFaction': {'name': 'A'}, 'factions': []}) is None


def test_dodec_counts_as_large_port():
    data = system('A', faction('A', active=['Expansion']), faction('B', active=['Boom']))
    for type_ in ('Dodec', 'Dodec Starport'):
        assert format_bgs_states(data, [station('B', type_=type_)]) == 'Expansion | 2nd: Boom'


def spansh_dump(*stations, body_stations=()):
    return {'system': {'stations': list(stations), 'bodies': [{'stations': list(body_stations)}]}}


def boom_b():
    return system('A', faction('A', active=['Expansion']), faction('B', active=['Boom']))


def dodec(name, owner='B', market=True, economies=None, primary='Industrial'):
    return {'name': name, 'type': 'Dodec Starport', 'services': ['Market'] if market else ['Shipyard'],
            'primaryEconomy': primary, 'economies': economies or {primary: 140.0, 'Agriculture': 100.0},
            'controllingFaction': owner}


def test_spansh_fills_a_missing_type_and_market():
    # EDSM's view of Pot Enterprise (Synuefai TM-L c24-19): no type and no market yet
    stations = [station('B', type_=None, market=False, economy='Tourism', name='Pot Enterprise')]
    assert format_bgs_states(boom_b(), stations) == 'Expansion'
    merge_spansh_stations(stations, spansh_dump(dodec('Pot Enterprise')))
    assert stations[0]['type'] == 'Dodec Starport' and stations[0]['haveMarket']
    assert stations[0]['economy'] == 'Tourism'   # EDSM's economy is kept
    assert format_bgs_states(boom_b(), stations) == 'Expansion | 2nd: Boom'


def test_spansh_overrides_a_wrong_edsm_type():
    # Col 285 Sector EY-W b16-3: EDSM still has the construction type
    stations = [station('B', type_='Planetary Outpost', name='The Better Casa Rodriguez')]
    merge_spansh_stations(stations, spansh_dump(dodec('The Better Casa Rodriguez')))
    assert format_bgs_states(boom_b(), stations) == 'Expansion | 2nd: Boom'


def test_spansh_overrides_a_missing_edsm_market():
    # Pegasi Sector ER-V c2-5: EDSM says Dodec but no market
    stations = [station('B', type_='Dodec', market=False, name='Troye Memorial Gateway')]
    merge_spansh_stations(stations, spansh_dump(dodec('Troye Memorial Gateway')))
    assert stations[0]['haveMarket']


def test_station_only_spansh_knows_is_added():
    # Cephei Sector EG-Y c13: Chamberlain Beacon isn't on EDSM at all
    stations = [station('B', type_='Outpost', name='Other')]
    merge_spansh_stations(stations, spansh_dump(dodec(
        'Chamberlain Beacon', primary='Refinery', economies={'Refinery': 140.0, 'Industrial': 125.0, 'Extraction': 5.0})))
    added = stations[1]
    assert (added['economy'], added['secondEconomy']) == ('Refinery', 'Industrial')
    assert added['controllingFaction'] == {'name': 'B'}
    assert format_bgs_states(boom_b(), stations) == 'Expansion | 2nd: Boom'
    assert merge_spansh_stations(None, spansh_dump(dodec('X')))[0]['name'] == 'X'


def test_spansh_planetary_stations_are_found():
    stations = [station('B', type_=None, economy=None, name='Surface Port')]
    merge_spansh_stations(stations, spansh_dump(body_stations=[
        {'name': 'surface port', 'type': 'Planetary Port', 'services': ['Market'], 'primaryEconomy': 'Refinery'}]))
    assert stations[0]['type'] == 'Planetary Port' and stations[0]['economy'] == 'Refinery'


def test_edsm_data_kept_when_spansh_has_nothing():
    stations = [station('B', type_='Coriolis Starport', name='Known')]
    assert merge_spansh_stations(stations, None) == [station('B', type_='Coriolis Starport', name='Known')]
    merge_spansh_stations(stations, spansh_dump({'name': 'Known'}))   # no type or services on Spansh
    assert stations[0]['type'] == 'Coriolis Starport' and stations[0]['haveMarket']

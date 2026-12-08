"""NetworkX, from the raw extract, must agree with every answer stored in Relate."""
from onewayout.verify import networkx_answer, relate_answer


def test_networkx_agrees_with_relate():
    nxa, rla = networkx_answer("berkeley"), relate_answer("berkeley")
    assert set(nxa) == set(rla)
    assert {k: v for k, v in nxa.items()} == rla

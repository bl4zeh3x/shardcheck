"""Deliberately includes one failure and one skip for reporter interoperability."""
import pytest


def test_pass():
    assert 2 + 2 == 4


def test_failure():
    assert 'observed' == 'expected'


@pytest.mark.skip(reason='intentional compatibility fixture')
def test_skip():
    pass

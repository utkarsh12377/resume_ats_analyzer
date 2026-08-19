"""The command line entry point."""

import json

import pytest

from app import main


def test_samples_report(capsys):
    assert main(['--use-samples']) == 0
    out = capsys.readouterr().out
    assert 'Overall' in out
    assert 'Recommendations' in out
    assert 'Matched skills' in out


def test_json_output(capsys):
    assert main(['--use-samples', '--json']) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload['mode'] == 'match'
    assert 0 <= payload['score'] <= 100


def test_resume_only_from_file(tmp_path, capsys, sample_resume):
    resume = tmp_path / 'resume.txt'
    resume.write_text(sample_resume, encoding='utf-8')
    assert main(['--resume', str(resume)]) == 0
    assert 'ATS readiness' in capsys.readouterr().out


def test_keyword_weight_flag(capsys):
    assert main(['--use-samples', '--json', '--keyword-weight', '100']) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload['details']['weights'] == {'keyword': 1.0, 'semantic': 0.0}


def test_no_arguments_prints_help(capsys):
    assert main([]) == 1
    assert 'usage' in capsys.readouterr().out.lower()


def test_unreadable_file_exits_cleanly(tmp_path):
    broken = tmp_path / 'resume.pdf'
    broken.write_bytes(b'not a pdf')
    with pytest.raises(SystemExit):
        main(['--resume', str(broken)])

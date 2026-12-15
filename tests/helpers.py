"""시험 공통. 데이터/는 읽기만 하고, 쓰는 시험은 임시 폴더 사본으로 한다."""
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "데이터"
CRIT = ROOT / "기준" / "판정기준.json"


def temp_copy(test) -> Path:
    d = Path(tempfile.mkdtemp(prefix="fc_test_"))
    test.addCleanup(shutil.rmtree, d, True)
    for f in DATA.glob("*.xlsx"):
        shutil.copy2(f, d / f.name)
    return d


def temp_dir(test) -> Path:
    d = Path(tempfile.mkdtemp(prefix="fc_test_"))
    test.addCleanup(shutil.rmtree, d, True)
    return d

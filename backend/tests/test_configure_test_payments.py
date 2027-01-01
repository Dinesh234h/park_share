from pathlib import Path
from dotenv import dotenv_values
import pytest

from scripts.configure_test_payments import configure


def test_configure_preserves_unrelated_values_and_webhook(tmp_path):
    path=tmp_path / ".env"
    path.write_text("# local settings\nDATABASE_URL=sqlite:///demo.db\nRAZORPAY_WEBHOOK_SECRET=existing-webhook\n")
    configure(path,"rzp_test_example","example-test-secret",environ={})
    values=dotenv_values(path)
    assert values["DATABASE_URL"]=="sqlite:///demo.db"
    assert values["RAZORPAY_WEBHOOK_SECRET"]=="existing-webhook"
    assert values["PARKSHARE_PAYMENT_MODE"]=="razorpay_test"
    assert values["RAZORPAY_KEY_ID"]=="rzp_test_example"
    assert values["RAZORPAY_KEY_SECRET"]=="example-test-secret"
    assert "# local settings" in path.read_text()


def test_configure_generates_separate_webhook(tmp_path):
    path=tmp_path / ".env"
    configure(path,"rzp_test_example","example-test-secret",environ={})
    values=dotenv_values(path)
    assert values["RAZORPAY_WEBHOOK_SECRET"]
    assert values["RAZORPAY_WEBHOOK_SECRET"]!=values["RAZORPAY_KEY_SECRET"]


@pytest.mark.parametrize("key,secret,env",[
    ("rzp_live_example","example",{}),
    ("rzp_test_example","",{}),
    ("rzp_test_example","example",{"PARKSHARE_ENV":"production"}),
    ("rzp_test_example","example",{"PARKSHARE_PAYMENT_MODE":"local_demo"}),
])
def test_configuration_rejects_invalid_live_and_shell_overrides(tmp_path,key,secret,env):
    path=tmp_path / ".env"
    path.write_text("DATABASE_URL=sqlite:///demo.db\n")
    before=path.read_bytes()
    with pytest.raises(ValueError):
        configure(path,key,secret,environ=env)
    assert path.read_bytes()==before

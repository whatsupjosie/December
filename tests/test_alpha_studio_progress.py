import pytest
from modules.studio_progress import validate

def test_alpha_form_is_persisted_without_changing_identity():
    alpha = dict(enabled=True,color="#ffce21",halo="#b6cd22",pattern="ribbon",accessory="bow",mood="auto",speed=.65,travel=1,hover=42,diameter=24)
    assert validate({"char":"pete","alpha":alpha}) == {"char":"pete","alpha":alpha}

@pytest.mark.parametrize("bad", [{"enabled":"true"},{"enabled":True,"color":"red"},{"enabled":True,"hover":900},{"enabled":True,"speed":float("nan")},{"enabled":True,"mood":"invalid"}])
def test_alpha_rejects_bad_data(bad):
    with pytest.raises(ValueError):
        validate({"alpha":bad})

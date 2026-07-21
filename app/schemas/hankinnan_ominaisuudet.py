from pydantic import BaseModel, ConfigDict
from typing import Optional

class HankinnanOminaisuudetBase(BaseModel):
    aromatic: Optional[str] = None
    aromatic_fi: Optional[str] = None
    crop: Optional[str] = None
    crop_fi: Optional[str] = None
    edible: Optional[str] = None
    edible_fi: Optional[str] = None
    endangered: Optional[str] = None
    endangered_fi: Optional[str] = None
    exotic: Optional[str] = None
    exotic_fi: Optional[str] = None
    flowering: Optional[str] = None
    flowering_fi: Optional[str] = None
    fragrant: Optional[str] = None
    fragrant_fi: Optional[str] = None
    fruit_bearing: Optional[str] = None
    fruit_bearing_fi: Optional[str] = None
    historical: Optional[str] = None
    historical_fi: Optional[str] = None
    house_plant: Optional[str] = None
    house_plant_fi: Optional[str] = None
    medicinal: Optional[str] = None
    medicinal_fi: Optional[str] = None
    native: Optional[str] = None
    native_fi: Optional[str] = None
    pollinator: Optional[str] = None
    pollinator_fi: Optional[str] = None
    resilient: Optional[str] = None
    resilient_fi: Optional[str] = None
    dangerous: Optional[str] = None
    dangerous_fi: Optional[str] = None
    seasonal: Optional[str] = None
    seasonal_fi: Optional[str] = None
    striking: Optional[str] = None
    striking_fi: Optional[str] = None
    unique: Optional[str] = None
    unique_fi: Optional[str] = None
    keep_it: Optional[str] = None
    keep_it_fi: Optional[str] = None

class HankinnanOminaisuudetCreate(HankinnanOminaisuudetBase):
    pass

class HankinnanOminaisuudetUpdate(HankinnanOminaisuudetBase):
    pass

class HankinnanOminaisuudet(HankinnanOminaisuudetBase):
    id: int
    hankintaID: int
    
    model_config = ConfigDict(from_attributes=True)

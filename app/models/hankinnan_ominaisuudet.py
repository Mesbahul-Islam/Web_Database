from .base import Base
from typing import Optional
from sqlalchemy import Column, ForeignKeyConstraint, Index, String, Text
from sqlalchemy import Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

class HankinnanOminaisuudet(Base):
    # Acquisition properties (Tags)
    __tablename__ = 'hankinnan_ominaisuudet'
    __table_args__ = (
        ForeignKeyConstraint(['hankintaID'], ['hankintatiedot.hankintaID'], name='hankinnan_ominaisuudet_ibfk_1'),
        Index('IDX_Hankinnan_ominaisuudet1', 'hankintaID', unique=True)
    )
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hankintaID: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    
    # Textual tags
    aromatic: Mapped[Optional[str]] = mapped_column(Text)
    aromatic_fi: Mapped[Optional[str]] = mapped_column(Text)
    crop: Mapped[Optional[str]] = mapped_column(Text)
    crop_fi: Mapped[Optional[str]] = mapped_column(Text)
    edible: Mapped[Optional[str]] = mapped_column(Text)
    edible_fi: Mapped[Optional[str]] = mapped_column(Text)
    endangered: Mapped[Optional[str]] = mapped_column(Text)
    endangered_fi: Mapped[Optional[str]] = mapped_column(Text)
    exotic: Mapped[Optional[str]] = mapped_column(Text)
    exotic_fi: Mapped[Optional[str]] = mapped_column(Text)
    flowering: Mapped[Optional[str]] = mapped_column(Text)
    flowering_fi: Mapped[Optional[str]] = mapped_column(Text)
    fragrant: Mapped[Optional[str]] = mapped_column(Text)
    fragrant_fi: Mapped[Optional[str]] = mapped_column(Text)
    fruit_bearing: Mapped[Optional[str]] = mapped_column(Text)
    fruit_bearing_fi: Mapped[Optional[str]] = mapped_column(Text)
    historical: Mapped[Optional[str]] = mapped_column(Text)
    historical_fi: Mapped[Optional[str]] = mapped_column(Text)
    house_plant: Mapped[Optional[str]] = mapped_column(Text)
    house_plant_fi: Mapped[Optional[str]] = mapped_column(Text)
    medicinal: Mapped[Optional[str]] = mapped_column(Text)
    medicinal_fi: Mapped[Optional[str]] = mapped_column(Text)
    native: Mapped[Optional[str]] = mapped_column(Text)
    native_fi: Mapped[Optional[str]] = mapped_column(Text)
    pollinator: Mapped[Optional[str]] = mapped_column(Text)
    pollinator_fi: Mapped[Optional[str]] = mapped_column(Text)
    resilient: Mapped[Optional[str]] = mapped_column(Text)
    resilient_fi: Mapped[Optional[str]] = mapped_column(Text)
    dangerous: Mapped[Optional[str]] = mapped_column(Text)
    dangerous_fi: Mapped[Optional[str]] = mapped_column(Text)
    seasonal: Mapped[Optional[str]] = mapped_column(Text)
    seasonal_fi: Mapped[Optional[str]] = mapped_column(Text)
    striking: Mapped[Optional[str]] = mapped_column(Text)
    striking_fi: Mapped[Optional[str]] = mapped_column(Text)
    unique: Mapped[Optional[str]] = mapped_column(Text)
    unique_fi: Mapped[Optional[str]] = mapped_column(Text)
    keep_it: Mapped[Optional[str]] = mapped_column(Text)
    keep_it_fi: Mapped[Optional[str]] = mapped_column(Text)

    # Relationships
    hankintatiedot: Mapped['Hankintatiedot'] = relationship('Hankintatiedot', back_populates='hankinnan_ominaisuudet')

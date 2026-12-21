from datetime import timedelta
from feast import Entity, FeatureView, Field, FileSource
from feast.types import Float64, Int64, String
from feast.value_type import ValueType

F = r"C:\Users\Jorjm\Documents\hue_project\data\feast"

house = Entity(name="house", join_keys=["house"], value_type=ValueType.INT64)
region_day = Entity(name="region_day", join_keys=["region_day"], value_type=ValueType.STRING)
day = Entity(name="day", join_keys=["day"], value_type=ValueType.STRING)

weather_fv = FeatureView(
    name="weather",
    entities=[region_day],
    ttl=timedelta(hours=2),
    schema=[Field(name="temperature", dtype=Float64),
            Field(name="humidity", dtype=Float64),
            Field(name="pressure", dtype=Float64),
            Field(name="weather", dtype=String)],
    source=FileSource(path=F + r"\weather.parquet",
                      timestamp_field="event_timestamp"),
)

calendar_fv = FeatureView(
    name="calendar",
    entities=[day],
    ttl=timedelta(hours=25),
    schema=[Field(name="is_holiday", dtype=Int64),
            Field(name="weekday", dtype=Int64),
            Field(name="is_weekend", dtype=Int64)],
    source=FileSource(path=F + r"\calendar.parquet",
                      timestamp_field="event_timestamp"),
)

house_fv = FeatureView(
    name="house_meta",
    entities=[house],
    ttl=timedelta(days=10000),
    schema=[Field(name="cover", dtype=Float64),
            Field(name="house_type", dtype=String),
            Field(name="facing", dtype=String),
            Field(name="hvac", dtype=String),
            Field(name="rental_units", dtype=Float64),
            Field(name="ev_kwh", dtype=Float64),
            Field(name="has_ac", dtype=Float64),
            Field(name="gas_heat", dtype=Float64),
            Field(name="elec_heat", dtype=Float64)],
    source=FileSource(path=F + r"\house_meta.parquet",
                      timestamp_field="event_timestamp"),
)
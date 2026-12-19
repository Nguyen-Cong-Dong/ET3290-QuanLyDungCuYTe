from datetime import datetime, timedelta, timezone
import struct


def datetimeoffset_from_odbc(raw):
    """SQL_SS_TIMESTAMPOFFSET_STRUCT: 6 short, fraction ns, offset hour/minute."""
    year,month,day,hour,minute,second,fraction,offset_hour,offset_minute=struct.unpack("<6hI2h",raw)
    offset=timezone(timedelta(hours=offset_hour,minutes=offset_minute))
    return datetime(year,month,day,hour,minute,second,fraction//1000,tzinfo=offset)


def configure_types(connection):
    connection.add_output_converter(-155,datetimeoffset_from_odbc)
    return connection

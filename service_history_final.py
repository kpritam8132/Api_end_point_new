from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from clickhouse_connect import get_client
from datetime import datetime
import os
import uvicorn

app = FastAPI(title="Vehicle Service History API Combined")

# -----------------------------
# 1. Connect to ClickHouse
# -----------------------------
# client = get_client(
#     host='localhost',
#     port=8123,
#     username='admin',
#     password='changeme'
# )

client = get_client(
    host=os.getenv("CH_HOST", "localhost"),
    username=os.getenv("CH_USER", "admin"),
    password=os.getenv("CH_PASS", "changeme"),
    port=int(os.getenv("CH_PORT", "8123")),
    database=os.getenv("CH_DB", "vehicle_db")
)

# -----------------------------
# 2. Create database & tables
# -----------------------------
client.command("CREATE DATABASE IF NOT EXISTS vehicle_db")

# Table for basic schema
client.command("""
CREATE TABLE IF NOT EXISTS vehicle_db.service_history_basic
(
    vehicleNumber String,
    dealerName String,
    totalAmmount String,
    dateOfSVC String,
    dealerNo String,
    serviceType String,
    noOfRo String,
    mileAge String,
    typeOfPayment String
)
ENGINE = MergeTree
ORDER BY vehicleNumber
""")

# Table for detailed schema
client.command("""
CREATE TABLE IF NOT EXISTS vehicle_db.service_history_detailed
(
    vehicleNumber String,
    labourAmount Float64,
    partAmount Float64,
    totalAmount Float64,
    dateOfBill String,
    repairOrderDate String,
    dealerAddress String,
    groupOfParent String,
    srVehicleCd String,
    cdLoc String,
    nameOfSA String,
    noOfJobCard String,
    dateOfSVC String,
    noOfRO String,
    dealerName String,
    dealerNo UInt32,
    mileage UInt32,
    serviceType String,
    typOfPayment Nullable(String)
)
ENGINE = MergeTree
ORDER BY vehicleNumber
""")

# Table for vehicle basic info
client.command("""
CREATE TABLE IF NOT EXISTS vehicle_db.vehicle_basic_info
(
    OWNER_NAME String,
    PRESENT_ADDRESS String,
    PERMANENT_ADDRESS String,
    CHASSIS_NUMBER String,
    VEHICLE_TYPE String,
    VEHICLE_CLASS String,
    FIT_UP_TO String,
    INSURANCE_UPTO String,
    TAX_UPTO String,
    TAX_PAID_UPTO String,
    VEHICLE_GROSS_WEIGHT String,
    UNLADEN_WEIGHT String,
    PUCC_UPTO String,
    PERMIT_NUMBER Nullable(String),
    NATIONAL_PERMIT_NUMBER String,
    NATIONAL_PERMIT_UPTO String,
    NATIONAL_PERMIT_ISSUED_BY String,
    PERMIT_ISSUE_DATE String,
    PERMIT_VALID_FROM String,
    PERMIT_VALID_UPTO String,
    PERMIT_TYPE Nullable(String),
    REGISTRATION_DATE String
)
ENGINE = MergeTree
ORDER BY CHASSIS_NUMBER
""")

# -----------------------------
# 3a. Basic JSON schema
# -----------------------------
class ServiceDetailBasic(BaseModel):
    dealerName: str
    totalAmmount: str
    dateOfSVC: str
    dealerNo: str
    serviceType: str
    noOfRo: str
    mileAge: str
    typeOfPayment: str

class ResultBasic(BaseModel):
    vehicleNumber: str
    serviceHistoryDetails: List[ServiceDetailBasic]

class ServicePayloadBasic(BaseModel):
    code: int
    message: str
    result: ResultBasic

# -----------------------------
# 3b. Detailed JSON schema
# -----------------------------
class ServiceDetailDetailed(BaseModel):
    labourAmount: float
    partAmount: float
    totalAmount: float
    dateOfBill: str
    repairOrderDate: str
    dealerAddress: str
    groupOfParent: str
    srVehicleCd: str
    cdLoc: str
    nameOfSA: str
    noOfJobCard: str
    dateOfSVC: str
    noOfRO: str
    dealerName: str
    dealerNo: int
    mileage: int
    serviceType: str
    typOfPayment: Optional[str] = None

class ResultDetailed(BaseModel):
    vehicleNumber: str
    serviceHistoryDetails: List[ServiceDetailDetailed]

class ServicePayloadDetailed(BaseModel):
    code: int
    message: str
    result: ResultDetailed

# -----------------------------
# 3c. Vehicle basic info schema
# -----------------------------
class VehicleBasicInfoData(BaseModel):
    OWNER_NAME: str
    PRESENT_ADDRESS: str
    PERMANENT_ADDRESS: str
    CHASSIS_NUMBER: str
    VEHICLE_TYPE: str
    VEHICLE_CLASS: str
    FIT_UP_TO: str
    INSURANCE_UPTO: str
    TAX_UPTO: str
    TAX_PAID_UPTO: str
    VEHICLE_GROSS_WEIGHT: str
    UNLADEN_WEIGHT: str
    PUCC_UPTO: str
    PERMIT_NUMBER: Optional[str] = None
    NATIONAL_PERMIT_NUMBER: Optional[str] = ""
    NATIONAL_PERMIT_UPTO: Optional[str] = ""
    NATIONAL_PERMIT_ISSUED_BY: Optional[str] = ""
    PERMIT_ISSUE_DATE: Optional[str] = ""
    PERMIT_VALID_FROM: Optional[str] = ""
    PERMIT_VALID_UPTO: Optional[str] = ""
    PERMIT_TYPE: Optional[str] = None
    REGISTRATION_DATE: str

class VehicleBasicPayload(BaseModel):
    code: int
    result: VehicleBasicInfoData

# -----------------------------
# 4a. Endpoint for basic schema
# -----------------------------
@app.post("/insert_service_history_basic")
def insert_service_history_basic(payload: ServicePayloadBasic):
    try:
        vehicle_number = payload.result.vehicleNumber
        service_records = payload.result.serviceHistoryDetails
        insert_data = []

        for svc in service_records:
            try:
                date_str = datetime.strptime(svc.dateOfSVC, "%d/%m/%Y").strftime("%Y-%m-%d")
            except ValueError:
                date_str = svc.dateOfSVC

            insert_data.append([
                vehicle_number,
                svc.dealerName,
                svc.totalAmmount,
                date_str,
                svc.dealerNo,
                svc.serviceType,
                svc.noOfRo,
                svc.mileAge,
                svc.typeOfPayment
            ])

        client.insert(
            'vehicle_db.service_history_basic',
            insert_data,
            column_names=[
                'vehicleNumber',
                'dealerName',
                'totalAmmount',
                'dateOfSVC',
                'dealerNo',
                'serviceType',
                'noOfRo',
                'mileAge',
                'typeOfPayment'
            ]
        )
        return {"status": "success", "rows_inserted": len(insert_data)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------------
# 4b. Endpoint for detailed schema
# -----------------------------
@app.post("/insert_service_history_detailed")
def insert_service_history_detailed(payload: ServicePayloadDetailed):
    try:
        vehicle_number = payload.result.vehicleNumber
        service_records = payload.result.serviceHistoryDetails
        insert_data = []

        def convert_date(d):
            try:
                return datetime.strptime(d, "%d/%m/%Y").strftime("%Y-%m-%d")
            except:
                return d

        for svc in service_records:
            insert_data.append([
                vehicle_number,
                svc.labourAmount,
                svc.partAmount,
                svc.totalAmount,
                convert_date(svc.dateOfBill),
                convert_date(svc.repairOrderDate),
                svc.dealerAddress,
                svc.groupOfParent,
                svc.srVehicleCd,
                svc.cdLoc,
                svc.nameOfSA,
                svc.noOfJobCard,
                convert_date(svc.dateOfSVC),
                svc.noOfRO,
                svc.dealerName,
                svc.dealerNo,
                svc.mileage,
                svc.serviceType,
                svc.typOfPayment
            ])

        client.insert(
            'vehicle_db.service_history_detailed',
            insert_data,
            column_names=[
                'vehicleNumber',
                'labourAmount',
                'partAmount',
                'totalAmount',
                'dateOfBill',
                'repairOrderDate',
                'dealerAddress',
                'groupOfParent',
                'srVehicleCd',
                'cdLoc',
                'nameOfSA',
                'noOfJobCard',
                'dateOfSVC',
                'noOfRO',
                'dealerName',
                'dealerNo',
                'mileage',
                'serviceType',
                'typOfPayment'
            ]
        )
        return {"status": "success", "rows_inserted": len(insert_data)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------------
# 4c. Endpoint for vehicle basic info
# -----------------------------
@app.post("/insert_vehicle_basic_info")
def insert_vehicle_basic_info(payload: VehicleBasicPayload):
    try:
        v = payload.result
        insert_data = [[
            v.OWNER_NAME,
            v.PRESENT_ADDRESS,
            v.PERMANENT_ADDRESS,
            v.CHASSIS_NUMBER,
            v.VEHICLE_TYPE,
            v.VEHICLE_CLASS,
            v.FIT_UP_TO,
            v.INSURANCE_UPTO,
            v.TAX_UPTO,
            v.TAX_PAID_UPTO,
            v.VEHICLE_GROSS_WEIGHT,
            v.UNLADEN_WEIGHT,
            v.PUCC_UPTO,
            v.PERMIT_NUMBER,
            v.NATIONAL_PERMIT_NUMBER,
            v.NATIONAL_PERMIT_UPTO,
            v.NATIONAL_PERMIT_ISSUED_BY,
            v.PERMIT_ISSUE_DATE,
            v.PERMIT_VALID_FROM,
            v.PERMIT_VALID_UPTO,
            v.PERMIT_TYPE,
            v.REGISTRATION_DATE
        ]]

        client.insert(
            'vehicle_db.vehicle_basic_info',
            insert_data,
            column_names=[
                'OWNER_NAME', 'PRESENT_ADDRESS', 'PERMANENT_ADDRESS', 'CHASSIS_NUMBER',
                'VEHICLE_TYPE', 'VEHICLE_CLASS', 'FIT_UP_TO', 'INSURANCE_UPTO',
                'TAX_UPTO', 'TAX_PAID_UPTO', 'VEHICLE_GROSS_WEIGHT', 'UNLADEN_WEIGHT',
                'PUCC_UPTO', 'PERMIT_NUMBER', 'NATIONAL_PERMIT_NUMBER', 'NATIONAL_PERMIT_UPTO',
                'NATIONAL_PERMIT_ISSUED_BY', 'PERMIT_ISSUE_DATE', 'PERMIT_VALID_FROM',
                'PERMIT_VALID_UPTO', 'PERMIT_TYPE', 'REGISTRATION_DATE'
            ]
        )

        return {"status": "success", "message": "Vehicle basic info inserted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------------
# 5. Run FastAPI server
# -----------------------------
if __name__ == "__main__":
    uvicorn.run("service_history_final:app", host="0.0.0.0", port=8000, reload=True)


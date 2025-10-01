# # Control de Movilidades: Procesos

#! pip install pip --upgrade --quiet
#·! pip install signxml --quiet

#!cd /work/successfactors/ && pip install . --quiet # Paquete personalizado de SuccessFactors
# !cd /work/successfactors/ && pip install -e . --quiet

# !pip uninstall successfactors --yes

import sys, os
sys.path.append(os.path.dirname(__file__))

import successfactors

import requests
import base64
import json
import os
import pandas
#import successfactors  
import time
import typing
import uuid
import re

from datetime import datetime, timedelta
from lxml import etree
from signxml import XMLSigner, methods
from urllib.parse import urlencode, urljoin, urlparse

# Autenticación.
urls_authentication: dict[str:str] = {
    "token"          : "https://api41preview.sapsf.com/oauth/token"}

def load_json(*, file_path) -> dict:
    """
    Carga un archivo JSON y devuelve su contenido en forma de diccionario.

    Parámetros:
        file_path (str): Ruta del archivo JSON que se desea cargar.

    Retorna:
        dict: Diccionario que representa el contenido del archivo JSON.

    Excepciones:
        FileNotFoundError: Si el archivo especificado en 'file_path' no existe.
        json.JSONDecodeError: Si el archivo no contiene un JSON válido.
    """
    with open(file=file_path, mode='r', encoding='utf-8') as json_file:
        return json.load(json_file)



def unix_date_to_date(unix_date):

    if pandas.isnull(unix_date):
        return None

    # Regex que captura los milisegundos con signo y opcionalmente ignora el offset
    m = re.match(r"^/Date\(\s*(?P<ms>-?\d+)(?:[+-]\d+)?\s*\)/$", unix_date)
    if not m:
        # Si no coincide el formato, devolvemos el original o lanzamos
        return unix_date

    ms = int(m.group("ms"))
    # Para restablecer al formato de fecha por defecto, eliminar ".strftime("%d-%m-%Y")".
    return datetime.fromtimestamp(ms/1000)#.strftime("%d-%m-%Y")



@successfactors.time_elapsed
def clean_dataset(
    *,
    dataset         : pandas.DataFrame,
    columns_to_drop : list[str],
    dict_to_rename  : dict[str:str]) -> pandas.DataFrame:

    # Elimina las columnas.
    dataset = dataset.drop(columns=columns_to_drop, inplace=False, errors="raise")

    list_unix_dates = [column for column in dataset if "date" in column.lower()]

    if not (len(list_unix_dates) == 0):
        # Convierte el tipo de dato de las columnas de Fecha.
        dataset[list_unix_dates] = dataset[list_unix_dates].map(
            func = lambda value: unix_date_to_date(unix_date=value))
    
    if not (dict_to_rename == None):
        # Renombra las columnas.
        dataset.rename(columns=dict_to_rename, inplace=True)

    return dataset



def search_variable(
    *,
    dataset: pandas.DataFrame,
    keyword: str) -> pandas.DataFrame:

    return [column for column in dataset.columns if keyword in column]

TEST_CLIENT_ID  : str = "NGE0NDJlZjk0ZjY5Y2RlODAxZWUxYzczODFjYw"
TEST_NAME_ID    : str = "PHRADMIN"
TEST_COMPANY_ID : str = "bancodecreT2"

URL_BASE: str = "https://api41preview.sapsf.com"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Rutas a los archivos dentro de la carpeta auth
PRIVATE_KEY_PATH = os.path.join(BASE_DIR, "auth", "private_key.pem")
CERTIFICATE_PATH = os.path.join(BASE_DIR, "auth", "certificate.pem")

#with open(file="/work/bci/test/authentication/private_key.pem", mode="rb") as PRIVATE_KEY_PEM:
#    PRIVATE_KEY_PEM = PRIVATE_KEY_PEM.read()

#with open(file="/work/bci/test/authentication/certificate.pem", mode="rb") as CERTIFICATE_PEM:
#    CERTIFICATE_PEM = CERTIFICATE_PEM.read()

# Leer los archivos
with open(PRIVATE_KEY_PATH, "rb") as f:
    PRIVATE_KEY_PEM = f.read()

with open(CERTIFICATE_PATH, "rb") as f:
    CERTIFICATE_PEM = f.read()

saml_assertion:str = successfactors.new_saml_assertion(
    issuer          = "www.myidp.com",
    name_id         = TEST_NAME_ID,
    recipient       = urls_authentication["token"],
    audience        = "www.successfactors.com",
    client_id       = TEST_CLIENT_ID,
    not_on_or_after = 12,
    certificate_pem = CERTIFICATE_PEM,
    private_key_pem = PRIVATE_KEY_PEM
)

access_token_response: dict[str:str] = successfactors.request_access_token(
    client_id      = TEST_CLIENT_ID,
    company_id     = TEST_COMPANY_ID,
    endpoint       = urls_authentication["token"],
    new_token      = False,
    saml_assertion = saml_assertion)

access_token = access_token_response["access_token"]

successfactors.access_token_validation(
    url_base     = URL_BASE,
    access_token = access_token_response["access_token"])

headers: dict[str:str] = {"Authorization": f"Bearer {access_token}"}

params: dict[str, str] = {"$format": "json"}



# Carga archivo JSON que contiene los endpointes de la API.
#API_ENDPOINTS = load_json(file_path="/work/bci/test/json_objects/API_Endopoints.json")
API_ENDPOINTS_PATH = os.path.join(BASE_DIR, "API_Endopoints.json")
API_ENDPOINTS = load_json(file_path=API_ENDPOINTS_PATH)

# Diccionario de Campos para el reporte: "Control de Movilidades: Procesos".
#MAPEO_PROCESOS = load_json(file_path="/work/bci/test/json_objects/mapeo_control_movilidades_procesos.json")
MAPEO_PROCESOS_PATH = os.path.join(BASE_DIR, "mapeo_control_movilidades_procesos.json")
MAPEO_PROCESOS = load_json(file_path=MAPEO_PROCESOS_PATH)

FILTRO_MOTIVOS_EVENTO = ["CD_01", "CD_03", "DS_01", "DS_02"]

# # Importación de Entidades

# ### EmpJob

# Load: EmpJob
_data_EmpJob = successfactors.data_request(
    url     = API_ENDPOINTS["EmpJob"],
    headers = headers,
    params  = params | {
        "fromDate" : "1900-01-01",
        "$select"  : ",".join( MAPEO_PROCESOS["EmpJob"].keys() )
    }
)

_data_EmpJob = _data_EmpJob.drop_duplicates(keep="first", inplace=False, ignore_index=True)

data_EmpJob = clean_dataset(
    dataset         = _data_EmpJob,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["EmpJob"])

data_EmpJob = data_EmpJob.sort_values(
    by           = ["ID de Persona", "Fecha de Inicio", "seqNumber"],
    ascending    = [False, False, False],
    axis         = "index",
    ignore_index = True,
    inplace      = False)

data_EmpJob["ID de Movilidad"] = (
    data_EmpJob["ID de Persona"]
    +
    ( data_EmpJob["Fecha de Inicio"].dt.strftime("%d-%m-%Y").str.replace("-", "") )
    +
    ( data_EmpJob["ID de Tipo de Movilidad"].str.replace("_", "") )
)

"EmpJob: No existen filas duplicadas en el dataset c:" if data_EmpJob.shape[0] == data_EmpJob["ID de Movilidad"].nunique() else "EmpJob: Existen filas duplicadas en el dataset :c"

# ### FOCompany

# Load: FOCompany
_data_FOCompany = successfactors.data_request(
    url     = API_ENDPOINTS["FOCompany"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["FOCompany"].keys())})

# Transform: FOCompany
data_FOCompany = clean_dataset(
    dataset         = _data_FOCompany,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["FOCompany"])

data_FOCompany["Agrupador de Empresa"] = (
    data_FOCompany["ID de Agrupador de Empresa"].map({"1":"Banco", "2":"Filiales"})
)

# ### FOCostCenter

# Load: FOCostCenter
_data_FOCostCenter = successfactors.data_request(
    url     = API_ENDPOINTS["FOCostCenter"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["FOCostCenter"].keys())})

# Transform: FOCostCenter
data_FOCostCenter = clean_dataset(
    dataset         = _data_FOCostCenter,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["FOCostCenter"])

# ### FODepartment

# Load: FODepartment
_data_FODepartment = successfactors.data_request(
    url     = API_ENDPOINTS["FODepartment"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["FODepartment"].keys())})

# Transform: FODepartment
data_FODepartment = clean_dataset(
    dataset         = _data_FODepartment,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["FODepartment"])

# ### FOEventReason

# Load: FOEventReason
_data_FOEventReason = successfactors.data_request(
    url     = API_ENDPOINTS["FOEventReason"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["FOEventReason"].keys())})

# Transform: FOEventReason
data_FOEventReason = clean_dataset(
    dataset         = _data_FOEventReason,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["FOEventReason"])

# ### FOJobCode

# Load: FOJobCode
_data_FOJobCode = successfactors.data_request(
    url     = API_ENDPOINTS["FOJobCode"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["FOJobCode"].keys())})

# Transform: FOJobCode
data_FOJobCode = clean_dataset(
    dataset         = _data_FOJobCode,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["FOJobCode"])

# ### FOLocation

# Load: FOLocation
_data_FOLocation = successfactors.data_request(
    url     = API_ENDPOINTS["FOLocation"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["FOLocation"].keys())})

# Transform: FOLocation
data_FOLocation = clean_dataset(
    dataset         = _data_FOLocation,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["FOLocation"])

# ### FOPayGrade

# Load: FOPayGrade
_data_FOPayGrade = successfactors.data_request(
    url     = API_ENDPOINTS["FOPayGrade"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["FOPayGrade"].keys())})

# Transform: FOPayGrade
data_FOPayGrade = clean_dataset(
    dataset         = _data_FOPayGrade,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["FOPayGrade"])

# ### PerNationalId

# Load: PerNationalId
_data_PerNationalId = successfactors.data_request(
    url     = API_ENDPOINTS["PerNationalId"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["PerNationalId"].keys())})

# Transform: PerNationalId
data_PerNationalId = clean_dataset(
    dataset         = _data_PerNationalId,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["PerNationalId"])

# ### PerPersonal

# Load: PerPersonal
_data_PerPersonal = successfactors.data_request(
    url     = API_ENDPOINTS["PerPersonal"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["PerPersonal"].keys())})

# Transform: PerPersonal
data_PerPersonal = clean_dataset(
    dataset         = _data_PerPersonal,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["PerPersonal"])

# ### Position

# Load: Position
_data_Position = successfactors.data_request(
    url     = API_ENDPOINTS["Position"],
    headers = headers,
    params  = params | {
        "$select"  : ",".join(MAPEO_PROCESOS["Position"].keys())})

# Transform: Position
data_Position = clean_dataset(
    dataset         = _data_Position,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_PROCESOS["Position"])

# # Combinación de Datos

view_EmpJob = pandas.merge(
    left  = data_EmpJob,
    right = data_PerPersonal,
    on    = "ID de Persona",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# EmpEmployment <- PerNationalId
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_PerNationalId,
    on    = "ID de Persona",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# ### FOCompany

# [4] EmpJob <- FOCompany
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_FOCompany,
    on    = "ID de Empresa",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# ### FOCostCenter

# [5] EmpJob <- FOCostCenter
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_FOCostCenter,
    on    = "ID de Centro de Costo",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# ### FODepartment

# [6] EmpJob <- FODepartment
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_FODepartment,
    on    = "ID de Unidad Organizativa",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# ### FOEventReason

# [7] EmpJob <- FOEventReason
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_FOEventReason,
    on    = "ID de Tipo de Movilidad",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# ### FOJobCode

# [8] EmpJob <- FOJobCode
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_FOJobCode,
    on    = "ID de Cargo",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# ### FOLocation

# [9] EmpJob <- FOLocation
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_FOLocation,
    on    = "ID de Centro de Trabajo",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# ### FOPayGrade

# [10] EmpJob <- FOPayGrade
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_FOPayGrade,
    on    = "ID de Nivel de Cargo",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# ### Position

# [11] EmpJob <- Position
view_EmpJob = pandas.merge(
    left  = view_EmpJob,
    right = data_Position,
    on    = "ID de Posición",
    how   = "left")

print("data_EmpJob:", data_EmpJob.shape)
print("view_EmpJob:", view_EmpJob.shape)

"Correcto" if ( data_EmpJob.shape[0] == view_EmpJob.shape[0] ) else "Duplicidad"

# # Campos Calculados

view_EmpJob["Descripción del Cargo"] = view_EmpJob["Estamento"] + " " + view_EmpJob["Nivel de Cargo"]

# # Integración Actual-Anterior

COLUMNAS_ORDENADAS = pandas.Series(
    [
        "Fecha de Inicio",
        "seqNumber",
        "ID de Movilidad",

        "ID de Persona",
        "RUT de Persona",
        "Persona",
        #"ID de Movilidad",
        "ID de Posición",
        "Posición",
        "ID de Tipo de Movilidad",
        "Tipo de Movilidad",
        "ID de Centro de Trabajo",
        "Centro de Trabajo",
        "ID de Unidad Organizativa",
        "Unidad Organizativa",
        "ID de Centro de Costo",
        "Centro de Costo",
        "ID de Cargo",
        "Cargo",
        "Descripción del Cargo",
        "Estamento",
        "ID de Nivel de Cargo",
        "ID de Empresa",
        "Empresa",
        "ID de Agrupador de Empresa",
        "Agrupador de Empresa",
        "Código de Referencia",
        "Número de Horas",
        "Número de Horas de Posición",
        #"ID de Posición de Jefe Directo",
        "ID de Jefe Directo",
        "Nivel de Cargo"
    ]
)

view_EmpJob = view_EmpJob[COLUMNAS_ORDENADAS].copy()

columns_to_duplicate = pandas.Series(
    [
        "ID de Persona",
        "ID de Posición",
        "Posición",
        "ID de Centro de Trabajo",
        "Centro de Trabajo",
        "ID de Unidad Organizativa",
        "Unidad Organizativa",
        "ID de Centro de Costo",
        "Centro de Costo",
        "ID de Cargo",
        "Cargo",
        "Descripción del Cargo",
        "Estamento",
        "ID de Nivel de Cargo",
        "ID de Empresa",
        "Empresa",
        "ID de Agrupador de Empresa",
        "Agrupador de Empresa",
        "Número de Horas",
        "Número de Horas de Posición",
        #"ID de Posición de Jefe Directo",
        "ID de Jefe Directo",
        "Nivel de Cargo"
    ]
)

@successfactors.time_elapsed
def _transform(data:pandas.DataFrame, columns_to_duplicate:list[str]) -> pandas.DataFrame:

    data = data.sort_values(
        by        = ["ID de Persona", "Fecha de Inicio", "seqNumber"],
        ascending = [False, False, False],
        inplace   = False)

    # Crea el `dataset_b` que se convertirá en los datos anterioes.
    dataset_b = data[columns_to_duplicate].copy()

    # Crea una copia del `ID de Persona` que será utilizada y eliminada por `groupby`.
    dataset_b["user_id"] = dataset_b["ID de Persona"]

    # Renombra las columnas del dataset con el sufijo ` (Actual)`
    data.rename(columns={column: f"{column} (Actual)" for column in data.columns}, inplace=True)

    # Renombra las columnas del dataset con el sufijo ` (Anterior)`
    dataset_b.rename(columns={column: f"{column} (Anterior)" for column in dataset_b.columns}, inplace=True)

    # Aplicar shift dentro de cada grupo de `ID de Persona` en `dataset_b`.
    dataset_b = dataset_b.groupby(by = 'user_id (Anterior)', sort=False).shift(periods=-1, fill_value="-")

    # Concatena
    data = pandas.concat(objs=(data, dataset_b), axis="columns")

    return data

reporte = _transform(data=view_EmpJob, columns_to_duplicate=columns_to_duplicate)

FILTRO_MOTIVOS_EVENTO = ["CD_01", "CD_03", "DS_01", "DS_02"]

reporte = reporte[
    reporte["ID de Tipo de Movilidad (Actual)"].isin(FILTRO_MOTIVOS_EVENTO)].copy()

reporte

# # WorkFlow

# ## EmpWfRequest

#MAPEO_MOVILIDADES_COMPENSACIONES = load_json(
#    file_path="/work/bci/test/json_objects/mapeo_control_movilidades_compensaciones.json")

MAPEO_MOVILIDADES_PATH = os.path.join(BASE_DIR, "mapeo_control_movilidades_compensaciones.json")
MAPEO_MOVILIDADES_COMPENSACIONES = load_json(file_path=MAPEO_PROCESOS_PATH)

_df_EmpWfRequest = successfactors.data_request(
    url     = API_ENDPOINTS["EmpWfRequest"],
    headers = headers,
    params  = params | {
        "fromDate" : "1900-01-01",
        "$select" : ",".join( MAPEO_MOVILIDADES_COMPENSACIONES["EmpWfRequest"].keys() )
    }
)

df_EmpWfRequest = clean_dataset(
    dataset         = _df_EmpWfRequest,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_MOVILIDADES_COMPENSACIONES["EmpWfRequest"])

df_EmpWfRequest = df_EmpWfRequest[df_EmpWfRequest["ID de Tipo de Movilidad"].isin(FILTRO_MOTIVOS_EVENTO)].copy()

df_EmpWfRequest["ID de Movilidad"] = (
    df_EmpWfRequest["ID de Persona"]
    +
    ( df_EmpWfRequest["effectiveDate"].dt.strftime("%d-%m-%Y").str.replace("-", "") )
    +
    ( df_EmpWfRequest["ID de Tipo de Movilidad"]).str.replace("_", "") )

# ## WfRequest

_df_WfRequest = successfactors.data_request(
    url     = API_ENDPOINTS["WfRequest"],
    headers = headers,
    params  = params | {
        "$select" : ",".join( MAPEO_MOVILIDADES_COMPENSACIONES["WfRequest"].keys() )
    }
)

df_WfRequest = clean_dataset(
    dataset         = _df_WfRequest,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_MOVILIDADES_COMPENSACIONES["WfRequest"])

MAP_ESTADO_MOVILIDAD = {
    'COMPLETED' : 'COMPLETADO',
    'REJECTED'  : 'RECHAZADO',
    'SENTBACK'  : 'DEVUELTO',
    'CANCELLED' : 'CANCELADO',
    'PENDING'   : 'PENDIENTE'}

df_WfRequest["Estado de Movilidad"] = df_WfRequest["Estado de Movilidad"].map(MAP_ESTADO_MOVILIDAD)

# ## WfRequestComments

_df_WfRequestComments = successfactors.data_request(
    url     = API_ENDPOINTS["WfRequestComments"],
    headers = headers,
    params  = params | {
        "$select" : ",".join( MAPEO_MOVILIDADES_COMPENSACIONES["WfRequestComments"].keys() )
    }
)

df_WfRequestComments = clean_dataset(
    dataset         = _df_WfRequestComments,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_MOVILIDADES_COMPENSACIONES["WfRequestComments"])

df_WfRequestComments = (
    df_WfRequestComments
    .sort_values(
        by           = ["wfRequestId", "Fecha de Solicitud de Movilidad"],
        ascending    = False,
        inplace      = False,
        ignore_index = True)
)

df_WfRequestComments["Registros Totales"] = (df_WfRequestComments.groupby("wfRequestId").cumcount() + 1)

df_WfRequestComments = (
    df_WfRequestComments[df_WfRequestComments["Registros Totales"].isin([1, 2])]
    .reset_index(drop=True)
    .copy()
)

df_WfRequestComments = (
    df_WfRequestComments.pivot(
        index   = ["wfRequestId", "Fecha de Solicitud de Movilidad"],
        columns = "Registros Totales",
        values  = "comments")
    .reset_index(drop=False)
)

df_WfRequestComments = df_WfRequestComments.rename(
    columns = {
        1: "Comentario del Solicitante",
        2: "Comentario del Aprobador"},
    inplace = False)

df_WfRequestComments = df_WfRequestComments.groupby(by="wfRequestId", sort=False, as_index=False).first()

# ## WfRequestStep

_df_WfRequestStep = successfactors.data_request(
    url     = API_ENDPOINTS["WfRequestStep"],
    headers = headers,
    params  = params | {
        "$select" : ",".join( MAPEO_MOVILIDADES_COMPENSACIONES["WfRequestStep"].keys() )
    }
)

df_WfRequestStep = clean_dataset(
    dataset         = _df_WfRequestStep,
    columns_to_drop = "__metadata",
    dict_to_rename  = MAPEO_MOVILIDADES_COMPENSACIONES["WfRequestStep"])

df_WfRequestStep = df_WfRequestStep.sort_values(
    by        = ["wfRequestId", "Fecha de Aprobación de Movilidad"],
    ascending = False,
    inplace   = False)

df_WfRequestStep = df_WfRequestStep.groupby(by="wfRequestId", as_index=False).first()

# ## Merge WorkFlow

view_WF = pandas.merge(
    left  = df_EmpWfRequest,
    right = df_WfRequest,
    on    = "wfRequestId",
    how   = "left")

print("df_EmpWfRequest:", df_EmpWfRequest.shape)
print("view_WF:", view_WF.shape)

"Correcto" if ( df_EmpWfRequest.shape[0] == view_WF.shape[0] ) else "Duplicidad"

view_WF = pandas.merge(
    left  = view_WF,
    right = df_WfRequestComments,
    on    = "wfRequestId",
    how   = "left")

print("df_EmpWfRequest:", df_EmpWfRequest.shape)
print("view_WF:", view_WF.shape)

"Correcto" if ( df_EmpWfRequest.shape[0] == view_WF.shape[0] ) else "Duplicidad"

view_WF = pandas.merge(
    left  = view_WF,
    right = df_WfRequestStep,
    on    = "wfRequestId",
    how   = "left")

print("df_EmpWfRequest:", df_EmpWfRequest.shape)
print("view_WF:", view_WF.shape)
"Correcto" if ( df_EmpWfRequest.shape[0] == view_WF.shape[0] ) else "Duplicidad"

view_WF = view_WF[
    [
        'wfRequestId',
        'ID de Tipo de Movilidad',
        'ID de Persona',
        #'effectiveDate',
        'ID de Movilidad',
        'Fecha de Aplicación de Movilidad',
        'Estado de Movilidad',
        'Fecha de Solicitud de Movilidad',
        'Comentario del Solicitante',
        'Comentario del Aprobador',
        'wfRequestStepId',
        'Fecha de Aprobación de Movilidad',
        'ID Solicitante de Movilidad',
        'ID Primer Aprobador de Movilidad'
    ]
].copy()

view_WF["Fecha de Aplicación de Movilidad"] = view_WF["Fecha de Aplicación de Movilidad"].dt.strftime("%d-%m-%Y")
view_WF["Fecha de Solicitud de Movilidad"] = view_WF["Fecha de Solicitud de Movilidad"].dt.strftime("%d-%m-%Y")
view_WF["Fecha de Aprobación de Movilidad"] = view_WF["Fecha de Aprobación de Movilidad"].dt.strftime("%d-%m-%Y")

result = pandas.merge(
    left  = reporte,
    right = view_WF,
    left_on = "ID de Movilidad (Actual)",
    right_on = "ID de Movilidad",
    how="inner"
)

result = pandas.merge(
    left=result,
    right=data_PerPersonal.rename(columns={
        "ID de Persona":"ID Solicitante de Movilidad",
        "Persona":"Solicitante de Movilidad"}),
    on="ID Solicitante de Movilidad",
    how="left")

result = pandas.merge(
    left=result,
    right=data_PerPersonal.rename(columns={
        "ID de Persona":"ID Primer Aprobador de Movilidad",
        "Persona":"Primer Aprobador de Movilidad"}),
    on="ID Primer Aprobador de Movilidad",
    how="left")

result

print(reporte)

# === Exportar resultado final a CSV ===
import pandas as pd

try:
    # Si result es DataFrame
    result.to_csv("resultado_final.csv", index=False, encoding="utf-8-sig")
except AttributeError:
    # Si result es lista de diccionarios
    pd.DataFrame(result).to_csv("resultado_final.csv", index=False, encoding="utf-8-sig")

print("✅ Archivo CSV generado: resultado_final.csv")

import paramiko

# Datos de conexión SFTP (ajusta con tus credenciales reales)
sftp_host = "sftp41.sapsf.com"
sftp_port = 22
sftp_user = "6393571T"
sftp_password = "lUo9u3%Q1@aI"
remote_path = "/incoming/Prueba/resultado_final.csv"
local_path = "resultado_final.csv"

# Conexión SFTP y envío del archivo
try:
    transport = paramiko.Transport((sftp_host, sftp_port))
    transport.connect(username=sftp_user, password=sftp_password)

    sftp = paramiko.SFTPClient.from_transport(transport)
    sftp.put(local_path, remote_path)  # Subir archivo

    sftp.close()
    transport.close()
    print("✅ Archivo enviado correctamente a SFTP:", remote_path)

except Exception as e:
    print("❌ Error al enviar archivo SFTP:", str(e))

#print("✅ Archivo CSV generado: resultado_final.csv")
# <a style='text-dePcoration:none;line-height:16px;display:flex;color:#5B5B62;padding:10px;justify-content:end;' href='https://deepnote.com?utm_source=created-in-deepnote-cell&projectId=40d839f0-979b-4bb7-ab99-bfdb0cc14179' target="_blank">
# <img alt='Created in deepnote.com' style='display:inline;max-height:16px;margin:0px;margin-right:7.5px;' src='data:image/svg+xml;base64,PD94bWwgdmVyc2lvbj0iMS4wIiBlbmNvZGluZz0iVVRGLTgiPz4KPHN2ZyB3aWR0aD0iODBweCIgaGVpZ2h0PSI4MHB4IiB2aWV3Qm94PSIwIDAgODAgODAiIHZlcnNpb249IjEuMSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIiB4bWxuczp4bGluaz0iaHR0cDovL3d3dy53My5vcmcvMTk5OS94bGluayI+CiAgICA8IS0tIEdlbmVyYXRvcjogU2tldGNoIDU0LjEgKDc2NDkwKSAtIGh0dHBzOi8vc2tldGNoYXBwLmNvbSAtLT4KICAgIDx0aXRsZT5Hcm91cCAzPC90aXRsZT4KICAgIDxkZXNjPkNyZWF0ZWQgd2l0aCBTa2V0Y2guPC9kZXNjPgogICAgPGcgaWQ9IkxhbmRpbmciIHN0cm9rZT0ibm9uZSIgc3Ryb2tlLXdpZHRoPSIxIiBmaWxsPSJub25lIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiPgogICAgICAgIDxnIGlkPSJBcnRib2FyZCIgdHJhbnNmb3JtPSJ0cmFuc2xhdGUoLTEyMzUuMDAwMDAwLCAtNzkuMDAwMDAwKSI+CiAgICAgICAgICAgIDxnIGlkPSJHcm91cC0zIiB0cmFuc2Zvcm09InRyYW5zbGF0ZSgxMjM1LjAwMDAwMCwgNzkuMDAwMDAwKSI+CiAgICAgICAgICAgICAgICA8cG9seWdvbiBpZD0iUGF0aC0yMCIgZmlsbD0iIzAyNjVCNCIgcG9pbnRzPSIyLjM3NjIzNzYyIDgwIDM4LjA0NzY2NjcgODAgNTcuODIxNzgyMiA3My44MDU3NTkyIDU3LjgyMTc4MjIgMzIuNzU5MjczOSAzOS4xNDAyMjc4IDMxLjY4MzE2ODMiPjwvcG9seWdvbj4KICAgICAgICAgICAgICAgIDxwYXRoIGQ9Ik0zNS4wMDc3MTgsODAgQzQyLjkwNjIwMDcsNzYuNDU0OTM1OCA0Ny41NjQ5MTY3LDcxLjU0MjI2NzEgNDguOTgzODY2LDY1LjI2MTk5MzkgQzUxLjExMjI4OTksNTUuODQxNTg0MiA0MS42NzcxNzk1LDQ5LjIxMjIyODQgMjUuNjIzOTg0Niw0OS4yMTIyMjg0IEMyNS40ODQ5Mjg5LDQ5LjEyNjg0NDggMjkuODI2MTI5Niw0My4yODM4MjQ4IDM4LjY0NzU4NjksMzEuNjgzMTY4MyBMNzIuODcxMjg3MSwzMi41NTQ0MjUgTDY1LjI4MDk3Myw2Ny42NzYzNDIxIEw1MS4xMTIyODk5LDc3LjM3NjE0NCBMMzUuMDA3NzE4LDgwIFoiIGlkPSJQYXRoLTIyIiBmaWxsPSIjMDAyODY4Ij48L3BhdGg+CiAgICAgICAgICAgICAgICA8cGF0aCBkPSJNMCwzNy43MzA0NDA1IEwyNy4xMTQ1MzcsMC4yNTcxMTE0MzYgQzYyLjM3MTUxMjMsLTEuOTkwNzE3MDEgODAsMTAuNTAwMzkyNyA4MCwzNy43MzA0NDA1IEM4MCw2NC45NjA0ODgyIDY0Ljc3NjUwMzgsNzkuMDUwMzQxNCAzNC4zMjk1MTEzLDgwIEM0Ny4wNTUzNDg5LDc3LjU2NzA4MDggNTMuNDE4MjY3Nyw3MC4zMTM2MTAzIDUzLjQxODI2NzcsNTguMjM5NTg4NSBDNTMuNDE4MjY3Nyw0MC4xMjg1NTU3IDM2LjMwMzk1NDQsMzcuNzMwNDQwNSAyNS4yMjc0MTcsMzcuNzMwNDQwNSBDMTcuODQzMDU4NiwzNy43MzA0NDA1IDkuNDMzOTE5NjYsMzcuNzMwNDQwNSAwLDM3LjczMDQ0MDUgWiIgaWQ9IlBhdGgtMTkiIGZpbGw9IiMzNzkzRUYiPjwvcGF0aD4KICAgICAgICAgICAgPC9nPgogICAgICAgIDwvZz4KICAgIDwvZz4KPC9zdmc+' > </img>
# Created in <span style='font-weight:600;margin-left:4px;'>Deepnote</span></a>


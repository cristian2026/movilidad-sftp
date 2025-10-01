# successfactors/authentication.py
"""
Este código primero debe ser desarrollado en una notebook, probado y despues incluido.
"""

import base64
import uuid
import requests
from datetime import datetime, timedelta
from lxml import etree
from signxml import XMLSigner, methods
from successfactors.utils import time_elapsed
from urllib.parse import urljoin


@time_elapsed
def new_saml_assertion(
    *,
    issuer          : str = "www.myidp.com",          # Información del emisor de la SAML Assertion.
    name_id         : str,                            # ID de usuario SAP SuccessFactors que utiliza para acceder a las API
    recipient       : str,                            # URL del servidor API desde el que solicita el token OAuth.
    audience        : str = "www.successfactors.com", # Se utiliza para etiquetar la aserción SAML. Se acepta cualquier valor excepto un valor vacío. Por ejemplo, www.successfactors.com.
    client_id       : str,                            # Clave API (clientId) que ha obtenido después de registrar la aplicación cliente.
    not_on_or_after : int,                            # En minutos, tiempo de expiración de la SAML Assertion.
    private_key_pem : str,
    certificate_pem : str
    ) -> str:

    # Crea el ID y el Session Index.
    id_and_session_index: str = uuid.uuid4()

    # Calcula los tiempos de validez, se establecen como datetime estas variables para poder realizar los cálculos.
    issue_instant   : datetime = datetime.utcnow()                     # Tiempo de emisión actual en UTC.
    not_before      : datetime = issue_instant                         # Assertion no válida antes de este tiempo.
    not_on_or_after : datetime = issue_instant + timedelta(minutes=12) # Assertion no válida después de este tiempo.

    # Calcula los tiempos de validez.
    datetime_format : str = "%Y-%m-%dT%H:%M:%S.%fZ"
    issue_instant   : str = issue_instant.strftime(datetime_format)   # Tiempo de emisión actual en UTC.
    not_before      : str = not_before.strftime(datetime_format)      # Assertion no válida antes de este tiempo.
    not_on_or_after : str = not_on_or_after.strftime(datetime_format) # Assertion no válida después de este tiempo.

    # Plantilla XML de SAML Assertion con placeholders para los valores del diccionario.
    template_saml_assertion: str = f"""\
    <saml2:Assertion xmlns:saml2="urn:oasis:names:tc:SAML:2.0:assertion" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" ID="ID{id_and_session_index}" Version="2.0" IssueInstant="{issue_instant}">
        <saml2:Issuer>{issuer}</saml2:Issuer>
        <saml2:Subject>
            <saml2:NameID Format="urn:oasis:names:tc:SAML:1.1:nameid-format:unspecified">{name_id}</saml2:NameID>
            <saml2:SubjectConfirmation Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
                <saml2:SubjectConfirmationData NotOnOrAfter="{not_on_or_after}" Recipient="{recipient}"/>
            </saml2:SubjectConfirmation>
        </saml2:Subject>
        <saml2:Conditions NotBefore="{not_before}" NotOnOrAfter="{not_on_or_after}">
            <saml2:AudienceRestriction>
                <saml2:Audience>{audience}</saml2:Audience>
            </saml2:AudienceRestriction>
        </saml2:Conditions>
        <saml2:AuthnStatement AuthnInstant="{issue_instant}" SessionIndex="{id_and_session_index}">
            <saml2:AuthnContext>
                <saml2:AuthnContextClassRef>urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport</saml2:AuthnContextClassRef>
            </saml2:AuthnContext>
        </saml2:AuthnStatement>
        <saml2:AttributeStatement>
            <saml2:Attribute Name="api_key">
                <saml2:AttributeValue xsi:type="xs:string">{client_id}</saml2:AttributeValue>
            </saml2:Attribute>
        </saml2:AttributeStatement>
    </saml2:Assertion>\
    """

    # Configuración de la firma y codificación
    signer = XMLSigner(
        method              = methods.enveloped,
        signature_algorithm = "rsa-sha256",
        digest_algorithm    = "sha256",
        c14n_algorithm      = "http://www.w3.org/2001/10/xml-exc-c14n#"
    )

    # Convertir la cadena SAML en un objeto XML para poder firmarlo.
    xml_root = etree.fromstring(template_saml_assertion.encode("utf-8"))

    # Firmar el documento XML usando la clave privada y el certificado
    signed_root = signer.sign(xml_root, key=private_key_pem, cert=certificate_pem)

    # Convertir el XML firmado a una cadena con la declaración XML
    signed_xml_with_declaration: str = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n" + etree.tostring(signed_root).decode("utf-8")

    # Convertir la cadena XML firmada y con declaración a una cadena codificada en base64
    saml_assertion = base64.b64encode(signed_xml_with_declaration.encode("utf-8")).decode("utf-8")  # Codificar el XML firmado en base64

    return saml_assertion


# ================================================
#  Solicita un token de acceso.
# ================================================
@time_elapsed
def request_access_token(
    *,
    client_id      : str,
    company_id     : str,
    endpoint       : str,
    new_token      : bool = False,
    saml_assertion : str
    ):
    
    new_token_value: str = "true" if new_token else "false" # Establece el valor para new_token.

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
    }
    
    payload: dict[str:str] = {
        "assertion"  : saml_assertion,
        "client_id"  : client_id,
        "company_id" : company_id,
        "grant_type" : "urn:ietf:params:oauth:grant-type:saml2-bearer",
        "new_token"  : new_token_value
    }

    access_token_response = requests.post(
        data    = payload,
        headers = headers,
        url     = endpoint
    )

    if access_token_response.status_code == 200:
        return access_token_response.json()
    else:
        return "Falló la Petición de Datos."



# ================================================
#  Solicita un token de acceso.
# ================================================
@time_elapsed
def access_token_validation(
    *,
    url_base     : str,
    access_token : str
    ):

    endpoint:str = "/oauth/validate"

    headers: dict[str, str] = {
        "Authorization": f"Bearer {access_token}"
    }

    params: dict[str:str] = {
        "$format": "json"
    }

    try:
        access_token_validation_response = requests.get(
            headers = headers,
            url     = urljoin(base=url_base, url=endpoint),
            params  = params
        )

        if access_token_validation_response.status_code == 200:
            return access_token_validation_response.json()
        else:
            return access_token_validation_response.content
    
    except Exception as exception:
        return print(exception)
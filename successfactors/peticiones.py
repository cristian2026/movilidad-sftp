# successfactors/peticiones.py
import pandas
import requests
from successfactors.utils import time_elapsed
from urllib.parse import urlencode, urljoin

@time_elapsed
def data_request(
    *,
    url     : str,
    headers : dict[str:str],
    params  : dict[str:str],
    ) -> list[pandas.DataFrame]:
    """
    Realiza las peticiones de datos a cualquier entidad de la API. 
    """
    url = urljoin(
        base = url,
        url  = ( "?" + urlencode(params) )
    )

    datasets_to_concat: list[pandas.DataFrame] = []

    while( url is not None ):

        try:

            data_response = requests.get(
                url     = url,
                headers = headers,
                params  = None
            )

            if data_response.status_code == 200:
                datasets_to_concat.append(
                    pandas.DataFrame(
                        data  = data_response.json().get("d").get("results"),
                        dtype = "string",
                    )
                )
                url: str =  data_response.json().get("d").get("__next")
            else:
                return print(f"URL: {url}", f"Status Code: {data_response.status_code}")

        except:
            
            return print("Except:\n",f"\tURL: {url}", f"\tStatus Code: {data_response.status_code}", sep="\t")
    
    dataset: pandas.DataFrame = pandas.concat(
        objs         = datasets_to_concat,
        axis         = "index",
        join         = "outer",
        ignore_index = True
    )

    return dataset

@time_elapsed
def simple_data_request(
    *,
    url     : str,
    headers : dict[str:str],
    params  : dict[str:str],
    ) -> list[pandas.DataFrame]:

    url = urljoin(
        base = url,
        url  = ( "?" + urlencode(params) )
    )
    try:

        print(f"URL: {url}")
        data_response = requests.get(
            url     = url,
            headers = headers,
            params  = None
        )

        if data_response.status_code == 200:
            
            dataset = pandas.DataFrame(data=data_response.json().get("d").get("results"), dtype = "string")
            return dataset

        else:
            return print(f"Status Code: {data_response.status_code}")

    except:
        
        return print("Except:\n",f"\tURL: {url}", f"\tStatus Code: {data_response.status_code}", sep="\t")
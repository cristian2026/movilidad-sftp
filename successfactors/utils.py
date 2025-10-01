# successfactors/utils.py

import functools
import time
import typing


# ==================================================================
# Calcula el tiempo de ejecición de cuálquier función.
# ==================================================================
def time_elapsed(function:typing.Callable) -> typing.Callable:
    
    @functools.wraps(function)
    def wrapper(*args: typing.Any, **kwargs: typing.Any) -> typing.Any:
        
        start = time.perf_counter()
        result = function(**kwargs)
        end = time.perf_counter()
        
        print(f"Tiempo de ejecución de {function.__name__}:\t{end - start:.6f} segundos.")
        
        return result
    
    return wrapper
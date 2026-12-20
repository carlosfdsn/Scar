"""JSON-lines protocol on stdio. Only local host may issue typed actions."""
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from .core import Core


def main():
    core = Core(sys.argv[1])
    output_lock = threading.Lock()
    executor = ThreadPoolExecutor(max_workers=1)
    def emit(response):
        with output_lock:
            print(json.dumps(response, ensure_ascii=False), flush=True)
    def step(request):
        runner = Core(sys.argv[1], recover=False)
        try:
            emit({"id":request["id"],"result":runner.dispatch("step",request.get("body",{}))})
        except Exception as exc:
            emit({"id":request["id"],"error":str(exc)})
        finally:
            runner.store.close()
    try:
        for line in sys.stdin:
            request = {}
            try:
                if len(line) > 1_000_000:
                    raise ValueError("Mensagem excede o limite.")
                request = json.loads(line)
                if request["action"] == "step":
                    executor.submit(step,request)
                    continue
                result = core.dispatch(request["action"], request.get("body", {}))
                response = {"id": request["id"], "result": result}
            except Exception as exc:
                response = {"id": request.get("id"), "error": str(exc)}
            emit(response)
    finally:
        executor.shutdown(wait=True)
        core.store.close()


if __name__ == "__main__":
    main()

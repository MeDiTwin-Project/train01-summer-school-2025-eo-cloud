import litserve as ls

if __name__ == "__main__":
    api = ls.test_examples.SimpleLitAPI()

    # When running on machine with 4 GPUs, these are equivalent
    # server = ls.LitServer(api)
    # server = ls.LitServer(api, devices="auto")
    server = ls.LitServer(api, devices=3, workers_per_device=2)

    server.run(port=8000)

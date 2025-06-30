import time
for i in range (10):
    print (f"Hello from Docker {i} before sleep!")
    time.sleep(5)
    print (f"Hello from Docker {i} after sleep!")

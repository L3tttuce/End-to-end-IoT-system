import socket
from collections import defaultdict

def send_message(myTCPSocket, message):
    try:
        myTCPSocket.send(bytearray(str(message), encoding='utf-8'))
        # Receive the server's reply
        serverRespnse = myTCPSocket.recv(1024) # Byte size is somewhat arbitray
        if not serverRespnse:
            print("Server closed the connection.")
        print("Server replied:", serverRespnse.decode('utf-8'))
    except Exception as e:
        print("Error sending/receiving data:", e)

def run_client():
   
    # Dictionary of possible queries
    queries = defaultdict(list)
    queries["fridge"] = "What is the average moisture inside my kitchen fridge in the past three hours?" #replace english sentences with what the server will actually need to interpret
    queries["dishwasher"] = "What is the average water consumption per cycle in my smart dishwasher?"
    queries["electricity"] = "Which device consumed more electricity among my three IoT devices?"

    # Prompt user for server IP and port
    serverIP = input("Enter server IP address: ")
    if not serverIP:
        serverIP = "127.0.0.1"  # Defaults to local if user just presses enter

    port_input = input("Enter server port number: ")
    if not port_input:
        serverPort = 1024   # Defaults if user just presses enter
    else:
        try:
            serverPort = int(port_input)
        except ValueError:
            print("Invalid port. Exiting client.")
            return

    # Create the TCP socket
    myTCPSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Attempt to connect to the server
    try:
        myTCPSocket.connect((serverIP, serverPort))
        print("Server Connection Successful !")
    except Exception as e:
        print(f"Error: {e}")
        return

    # Prompt the user for messages and send them to the server (While is our infinite loop)
    print("Here is a list of valid queries:\n---" + '\n---'.join(queries.values()) + "\nYou can also try to input one of the three keywords:\n---" + '\n---'.join(queries.keys()))
    while True:
        message = input("Enter a query you want to send (type 'exit' to quit): ")
        # Exit requirement
        if message.lower() == 'exit':
            print("GoodBye !")
            break
        # Locate a substring that corresponds to a key in the possible query dictionary and send it.
        elif message:
            for query in queries:
                if query in message.lower():
                    if input("did you mean,\n" + queries[query] + "\ny/n:").lower() == "y":
                        message = queries[query]
                        print("MESSAGE BEING SENT " + message)
                        send_message(myTCPSocket, message)
        else:
            message = input("I cannot determine your query.\n")

    # Close the client socket
    myTCPSocket.close()

if __name__ == "__main__":
    run_client()

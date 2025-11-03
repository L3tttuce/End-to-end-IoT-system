
# End-to-End IoT System
## CECS327_SP25_Group26
Simple overview of use/purpose.

## Description

Our system is made up of a client and a server that communicate with each other through TCP. We also used neondb to store our database and dataniz to virtualize IOT devices. The user operates the client to send queries to the server which communicates with our database to create and maintain the necessary tables that store device readings. The server uses those tables to answer the client’s queries.

## Getting Started

### Dependencies

* Python 3.10 or higher
* TCP/IP support
* NeonDB database environment or other similar postgresql environment
* A Dataniz project 
* Libraries: psycopg2, socket, threading

### Executing program

* Make sure port fowarding is enabled if communicating over the internet to direct traffic to your machine's private IP.
* Open **server.py** and input your database connection information under line 10 (Connection settings)
* Run **server.py** in windows terminal (uses private IP).
* Enter the port you want to use to communicate.
* Run **client.py**
* Enter the IP address you want to connect to.
* Enter the port number you will use to connect.
* If everything has been connected properly then a connection success message should appear.
* Follow the prompt.
#### Datniz project with the following:
* Connection to neondb or other postgresql database.
* topic name: home/kitchen
* Destination Table Name: smart_devices
* smart devices that include keywords: Dishwasher, Fridge
* Sensors for Fridge: Fridge_Ammeter, Moisture Meter - Moisture meter, Fridge_Thermistor
* Sensors for Dishwasher: CurrentSensor-Ammeter, WaterSensor-WaterUsage
* Metadata for each device specifying their UID and device type (ex: Fridge, Dishwasher)
### Possible Errors
* Missing psycopg2: ```pip install psycopg2```
* No time zone found: ```pip install tzdata```
## Authors
Alexis Ramirez, Brian Benitez

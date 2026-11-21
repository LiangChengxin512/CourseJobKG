import getpass
import os
from neo4j import GraphDatabase

DATABASE = os.environ.get("NEO4J_DATABASE", "neo4j")


def connect():
    uri = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687")
    user = os.environ.get("NEO4J_USER", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD") or getpass.getpass("Neo4j password: ")
    return GraphDatabase.driver(uri, auth=(user, password))

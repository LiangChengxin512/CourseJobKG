import getpass
import os
from neo4j import GraphDatabase

DATABASE = os.environ.get("NEO4J_DATABASE", "neo4j")


# 根据配置创建 Neo4j 驱动，其他脚本用它打开数据库会话。
def connect():
    # 先读环境里的连接地址，没配就连本机的 7687 端口。
    uri = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687")
    # 先读环境里的用户名，没配就用 neo4j。
    user = os.environ.get("NEO4J_USER", "neo4j")
    # password = os.environ.get("NEO4J_PASSWORD") or getpass.getpass("Neo4j password: ")
    # 优先用环境变量中的密码，取不到有效值就用代码里的默认值。
    password = os.environ.get("NEO4J_PASSWORD") or '********'
    # 把地址和账号信息交给驱动，返回驱动对象。
    return GraphDatabase.driver(uri, auth=(user, password))

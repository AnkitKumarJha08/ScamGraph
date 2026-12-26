from datetime import datetime, timezone
from typing import Any
import networkx as nx

from app.core.config import settings

try:
    from neo4j import GraphDatabase
except ImportError:
    GraphDatabase = None


def _get_driver():
    if not GraphDatabase or not settings.neo4j_uri:
        return None
    try:
        driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        driver.verify_connectivity()
        return driver
    except Exception:
        return None


def sync_historical_record_to_neo4j(
    indicator: str,
    indicator_type: str,
    record_id: int,
    source_name: str,
    status: str,
    observed_at: str,
) -> bool:
    driver = _get_driver()
    if not driver:
        return False

    query = """
    MERGE (i:Indicator {normalized_value: $indicator})
      ON CREATE SET i.type = $indicator_type, i.created_at = $now
    MERGE (s:DataSource {name: $source_name})
    MERGE (r:HistoricalRecord {record_id: $record_id})
      SET r.status = $status, r.observed_at = $observed_at
    MERGE (i)-[hr:HAS_RECORD]->(r)
      SET hr.observed_at = $observed_at, hr.provenance = $source_name
    MERGE (r)-[:FROM_SOURCE]->(s)
    """
    try:
        with driver.session() as session:
            session.run(
                query,
                indicator=indicator,
                indicator_type=indicator_type,
                record_id=record_id,
                source_name=source_name,
                status=status,
                observed_at=observed_at,
                now=datetime.now(timezone.utc).isoformat(),
            )
        return True
    except Exception:
        return False
    finally:
        driver.close()


def sync_case_to_neo4j(
    case_id: int,
    title: str,
    status: str,
    linked_indicators: list[str],
    created_at: str,
) -> bool:
    driver = _get_driver()
    if not driver:
        return False

    try:
        with driver.session() as session:
            session.run(
                """
                MERGE (c:Case {case_id: $case_id})
                  SET c.title = $title, c.status = $status, c.created_at = $created_at
                """,
                case_id=case_id,
                title=title,
                status=status,
                created_at=created_at,
            )

            cleaned = [ind.strip() for ind in linked_indicators if ind.strip()]
            for ind in cleaned:
                session.run(
                    """
                    MERGE (c:Case {case_id: $case_id})
                    MERGE (i:Indicator {normalized_value: $ind})
                    MERGE (c)-[rel:INVESTIGATES]->(i)
                      SET rel.reason = 'Linked in investigation case', rel.observed_at = $created_at
                    """,
                    case_id=case_id,
                    ind=ind,
                    created_at=created_at,
                )

            # Link co-occurring indicators inside the same case with explicit provenance
            for idx in range(len(cleaned)):
                for jdx in range(idx + 1, len(cleaned)):
                    session.run(
                        """
                        MATCH (a:Indicator {normalized_value: $a})
                        MATCH (b:Indicator {normalized_value: $b})
                        MERGE (a)-[rel:LINKED_TO {case_id: $case_id}]->(b)
                          SET rel.reason = 'Co-referenced in Case #' + toString($case_id),
                              rel.confidence = 'case_association',
                              rel.observed_at = $created_at
                        """,
                        a=cleaned[idx],
                        b=cleaned[jdx],
                        case_id=case_id,
                        created_at=created_at,
                    )
        return True
    except Exception:
        return False
    finally:
        driver.close()


def query_neo4j_neighborhood(indicator: str, limit: int = 50) -> dict[str, Any] | None:
    driver = _get_driver()
    if not driver:
        return None

    cypher = """
    MATCH (center:Indicator {normalized_value: $indicator})
    OPTIONAL MATCH (center)-[r1]-(n1)
    OPTIONAL MATCH (n1)-[r2]-(n2)
    RETURN center, collect(DISTINCT n1)[0..$limit] AS hop1_nodes,
           collect(DISTINCT r1)[0..$limit] AS hop1_rels,
           collect(DISTINCT n2)[0..$limit] AS hop2_nodes,
           collect(DISTINCT r2)[0..$limit] AS hop2_rels
    """
    try:
        with driver.session() as session:
            result = session.run(cypher, indicator=indicator, limit=limit).single()
            if not result or not result["center"]:
                return {"engine": "neo4j", "nodes": [], "edges": [], "metrics": {}}

            nodes_map: dict[str, dict[str, Any]] = {}
            edges_list: list[dict[str, Any]] = []

            def add_node(node):
                if node is None:
                    return
                nid = str(node.element_id)
                if nid not in nodes_map:
                    labels = list(node.labels)
                    props = dict(node)
                    label = (
                        props.get("normalized_value")
                        or props.get("name")
                        or props.get("title")
                        or f"{labels[0] if labels else 'Node'} #{props.get('record_id', props.get('case_id', ''))}"
                    )
                    nodes_map[nid] = {
                        "id": nid,
                        "type": labels[0] if labels else "Unknown",
                        "label": label,
                        "properties": props,
                    }

            add_node(result["center"])
            for n in result["hop1_nodes"] + result["hop2_nodes"]:
                add_node(n)

            seen_edges = set()
            for rel in result["hop1_rels"] + result["hop2_rels"]:
                if rel is None:
                    continue
                eid = str(rel.element_id)
                if eid in seen_edges:
                    continue
                seen_edges.add(eid)
                edges_list.append(
                    {
                        "id": eid,
                        "source": str(rel.start_node.element_id),
                        "target": str(rel.end_node.element_id),
                        "relationship": rel.type,
                        "properties": dict(rel),
                    }
                )

            metrics = compute_networkx_metrics(list(nodes_map.values()), edges_list)
            return {
                "engine": "neo4j",
                "nodes": list(nodes_map.values()),
                "edges": edges_list,
                "metrics": metrics,
            }
    except Exception:
        return None
    finally:
        driver.close()


def compute_networkx_metrics(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
) -> dict[str, Any]:
    g = nx.Graph()
    for n in nodes:
        g.add_node(n["id"], type=n.get("type", "Unknown"), label=n.get("label", ""))
    for e in edges:
        g.add_edge(e["source"], e["target"], relationship=e.get("relationship", "RELATED"))

    if g.number_of_nodes() == 0:
        return {
            "node_count": 0,
            "edge_count": 0,
            "connected_components": 0,
            "top_degree_nodes": [],
        }

    centrality = nx.degree_centrality(g)
    ranked = sorted(centrality.items(), key=lambda x: x[1], reverse=True)[:5]
    top_nodes = [
        {
            "id": nid,
            "label": g.nodes[nid].get("label", nid),
            "degree": g.degree[nid],
            "degree_centrality": round(score, 4),
        }
        for nid, score in ranked
    ]

    return {
        "node_count": g.number_of_nodes(),
        "edge_count": g.number_of_edges(),
        "connected_components": nx.number_connected_components(g),
        "top_degree_nodes": top_nodes,
    }
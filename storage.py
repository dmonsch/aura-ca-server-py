import json
import redis
from datetime import datetime
from typing import List, Dict, Optional


class EmbeddingStorage:
    def __init__(self, host, port, password):
        self.redis_client = redis.Redis(host=host, port=port, password=password, decode_responses=True)

    def is_up(self):
        return self.redis_client.ping()

    def add_user(self, user_id: str):
        """Add a user to the Redis set."""
        self.redis_client.sadd("users", user_id)

    def has_user(self, user_id: str):
        return bool(self.redis_client.sismember("users", user_id))

    def add_data_source(self, user_id: str, data_source_id: str):
        """Add a data source to the user's set of data sources."""
        self.add_user(user_id)  # Ensure user exists
        self.redis_client.sadd(f"user:{user_id}:datasources", data_source_id)

    def store_embedding(self, user_id: str, data_source_id: str, embedding: List[float],
                        timestamp: Optional[datetime] = None):
        """Store an embedding for a user and data source at a specific timestamp."""
        self.add_data_source(user_id, data_source_id)  # Ensure data source exists
        timestamp = timestamp or datetime.utcnow()
        timestamp_str = timestamp.isoformat()  # Use ISO format for timestamps
        # Store embedding as JSON in a hash
        self.redis_client.hset(f"user:{user_id}:datasource:{data_source_id}:embeddings", timestamp_str,
                               json.dumps(embedding))

    def get_users(self) -> List[str]:
        """Retrieve all users."""
        return list(self.redis_client.smembers("users"))

    def get_data_sources(self, user_id: str) -> List[str]:
        """Retrieve all data sources associated with a user."""
        return list(self.redis_client.smembers(f"user:{user_id}:datasources"))

    def has_data_source(self, user_id: str, data_source_id: str) -> bool:
        return bool(self.redis_client.sismember(f"user:{user_id}:datasources", data_source_id))

    def get_embeddings(self, user_id: str, data_source_id: str) -> Dict[str, List[float]]:
        """
        Retrieve all embeddings and their timestamps for a user and data source.
        Returns a dictionary with timestamps as keys and embeddings as values.
        """
        embeddings_raw = self.redis_client.hgetall(f"user:{user_id}:datasource:{data_source_id}:embeddings")
        return {timestamp: json.loads(embedding) for timestamp, embedding in embeddings_raw.items()}

    def delete_user(self, user_id: str):
        """Delete a user and all associated data sources and embeddings."""
        # Delete data sources and embeddings for the user
        data_sources = self.get_data_sources(user_id)
        for data_source_id in data_sources:
            self.redis_client.delete(f"user:{user_id}:datasource:{data_source_id}:embeddings")
        # Delete the data sources set and user from the main set
        self.redis_client.delete(f"user:{user_id}:datasources")
        self.redis_client.srem("users", user_id)

    def delete_data_source(self, user_id: str, data_source_id: str):
        """Delete a specific data source and its embeddings for a user."""
        self.redis_client.delete(f"user:{user_id}:datasource:{data_source_id}:embeddings")
        self.redis_client.srem(f"user:{user_id}:datasources", data_source_id)

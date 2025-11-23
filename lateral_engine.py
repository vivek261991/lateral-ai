import os
import datetime
import uuid
import chromadb
from sentence_transformers import SentenceTransformer, util

class LateralEngine:
    def __init__(self, persistence_dir="lateral_memory"):
        """
        Initializes the Lateral Engine with ChromaDB and SentenceTransformer.
        """
        # Ensure persistence directory path is absolute
        self.persistence_dir = os.path.abspath(persistence_dir)

        print(f"Initializing Lateral Engine (Storage: {self.persistence_dir})...")

        # Initialize ChromaDB
        self.chroma_client = chromadb.PersistentClient(path=self.persistence_dir)

        # Create or get collection
        # We use cosine distance for semantic similarity
        self.collection = self.chroma_client.get_or_create_collection(
            name="thought_stream",
            metadata={"hnsw:space": "cosine"}
        )

        # Load Model
        model_name = 'all-MiniLM-L6-v2'
        print(f"Loading embedding model: {model_name}...")
        self.model = SentenceTransformer(model_name)

        # Define Category Anchors
        self.categories = {
            "work": "coding project meeting business deadline jira slack calendar schedule 10am 2pm conference zoom call standup",
            "personal": "family friends hobby health gym weekend dinner party movie relax sleep vacation",
            "ideas": "inspiration creative invention design concept dream thought epiphany eureka",
            "todo": "task list buy shop groceries remember chore errand do done check milk eggs bread"
        }
        # Pre-compute embeddings for efficiency
        print("Pre-computing category anchors...")
        self.category_embeddings = {
            k: self.model.encode(v) for k, v in self.categories.items()
        }

        print("Lateral Engine fully initialized.")

    def classify_thought(self, text):
        """
        Classifies the thought into one of the predefined categories.
        """
        if not text or not text.strip():
            return "uncategorized"

        embedding = self.model.encode(text)

        best_category = "uncategorized"
        highest_score = -1.0

        for category, anchor_embedding in self.category_embeddings.items():
            score = util.cos_sim(embedding, anchor_embedding).item()
            if score > highest_score:
                highest_score = score
                best_category = category

        return best_category

    def get_30_day_category_summary(self):
        """
        Returns a summary of thoughts from the last 30 days by category.
        """
        # Calculate cutoff date
        cutoff_date = (datetime.datetime.now() - datetime.timedelta(days=30)).isoformat()

        # Query ChromaDB
        # We fetch all metadata since the cutoff to aggregate locally
        # Ideally we'd use Chroma's aggregation if available, but Python is fine for local MVP
        try:
            # Fetch all metadata
            # For a "second brain" MVP, fetching 10-20k metadatas is trivial.
            results = self.collection.get(
                include=["metadatas"]
            )
        except Exception as e:
            print(f"Error fetching summary data: {e}")
            return {}

        metadatas = results['metadatas']

        summary = {k: 0 for k in self.categories.keys()}
        summary["uncategorized"] = 0

        for meta in metadatas:
            # Manual Date Filtering
            ts = meta.get("timestamp")
            if not ts or ts < cutoff_date:
                continue

            cat = meta.get("category", "uncategorized")
            if cat not in summary:
                summary[cat] = 0
            summary[cat] += 1

        return summary

    def retrieve_by_category(self, category: str, days: int = 30):
        """
        Retrieves all thoughts for a specific category within the given day range.
        Returns a list of dicts sorted by timestamp (newest first).
        """
        cutoff_date = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat()

        try:
            # Fetch all data to filter locally (simplest for MVP given metadata limitations)
            results = self.collection.get(
                include=["documents", "metadatas"] # ids are always returned
            )
        except Exception as e:
            print(f"Error fetching category data: {e}")
            return []

        # Parse and Filter
        parsed_results = []

        ids = results['ids']
        documents = results['documents']
        metadatas = results['metadatas']

        for i in range(len(ids)):
            meta = metadatas[i]
            ts = meta.get("timestamp")
            cat = meta.get("category", "uncategorized")

            # Filter by Category and Date
            if cat != category:
                continue
            if not ts or ts < cutoff_date:
                continue

            parsed_results.append({
                'id': ids[i],
                'text': documents[i],
                'timestamp': ts,
                'score': 0.0 # No similarity score relevant here (or 0 for perfect match)
            })

        # Sort by timestamp descending
        parsed_results.sort(key=lambda x: x['timestamp'], reverse=True)

        return parsed_results

    def get_storage_size_mb(self):
        """
        Calculates the total size of the persistence directory in MB.
        """
        total_size = 0
        try:
            for dirpath, dirnames, filenames in os.walk(self.persistence_dir):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    if not os.path.islink(fp):
                        total_size += os.path.getsize(fp)
            return round(total_size / (1024 * 1024), 2)
        except Exception:
            return 0.0

    def get_memory_stats(self):
        """
        Returns a dictionary with memory statistics.
        """
        count = self.collection.count()
        # Arbitrary "goal" for the battery percentage visualization (e.g. 1000 thoughts = 100%)
        capacity = 1000
        size_mb = self.get_storage_size_mb()

        return {
            "count": count,
            "capacity": capacity,
            "percentage": min(100, int((count / capacity) * 100)),
            "size_mb": size_mb
        }

    def save_thought(self, text: str) -> str:
        """
        Embeds and saves the thought to ChromaDB.
        Returns the ID of the saved thought.
        """
        if not text or not text.strip():
            return None

        # Generate ID and Metadata
        thought_id = str(uuid.uuid4())
        timestamp = datetime.datetime.now().isoformat()

        # Embed
        # .tolist() is required because Chroma expects python lists, not numpy arrays
        embedding = self.model.encode(text).tolist()

        # Classify
        category = self.classify_thought(text)

        # Save to Chroma
        self.collection.add(
            documents=[text],
            embeddings=[embedding],
            metadatas=[{"timestamp": timestamp, "category": category}],
            ids=[thought_id]
        )

        return thought_id

    def retrieve_related(self, text: str, n_results: int = 3, exclude_id: str = None):
        """
        Retrieves thoughts semantically similar to the input text.
        Optionally excludes a specific ID (useful to exclude the just-saved thought).
        """
        if not text or not text.strip():
            return []

        # Check if collection is empty to avoid errors
        if self.collection.count() == 0:
            return []

        embedding = self.model.encode(text).tolist()

        # We query for slightly more results to account for the exclusion
        # If we want 3, and we might exclude 1, we need to fetch at least 4 just in case.
        # However, if total count is less than request, Chroma might complain or return fewer.
        count = self.collection.count()
        query_n = n_results + 1 if exclude_id else n_results

        # Clamp query_n to actual count
        if query_n > count:
            query_n = count

        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=query_n
        )

        # Process results
        # Chroma returns lists of lists (one list per query embedding)
        ids = results['ids'][0]
        documents = results['documents'][0]
        metadatas = results['metadatas'][0]
        distances = results['distances'][0]

        parsed_results = []
        for i in range(len(ids)):
            if exclude_id and ids[i] == exclude_id:
                continue

            parsed_results.append({
                'id': ids[i],
                'text': documents[i],
                'timestamp': metadatas[i].get('timestamp'),
                'score': distances[i] # cosine distance: lower is closer (0=identical)
            })

            if len(parsed_results) >= n_results:
                break

        return parsed_results

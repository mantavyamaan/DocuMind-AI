import os

from store import get_vector_store, keyword_store_path

try:
    get_vector_store().delete_collection()
    # The keyword index holds the same documents, so it has to go too.
    if os.path.exists(keyword_store_path()):
        os.remove(keyword_store_path())
    print("Collection successfully deleted.")
except Exception as e:
    print(f"Error: {e}")

import requests
import os
import time
from config import HEADERS, GRAPHQL_URL
from utils import format_problem_folder, create_folder, get_file_extension
from leetcode_sync.queries import SUBMISSION_LIST_QUERY, SUBMISSION_DETAIL_QUERY, DIFFICULTY_QUERY

BASE_DIR = "problems"
LIMIT = 20 # per request

def fetch_all_submissions():
    offset = 0
    all_submissions = []

    while True:
        response = requests.post(
            GRAPHQL_URL,
            json={
                "query": SUBMISSION_LIST_QUERY,
                "variables": {"offset": offset, "limit": LIMIT}
            },
            headers=HEADERS
        )
        data = response.json()
        # print("Data fetched:", data)  # Debugging line
        submissions = data["data"]["submissionList"]["submissions"]

        if not submissions:
            break

        #keep only accepted submissions
        accepted = [s for s in submissions if s["statusDisplay"] == "Accepted"]
        all_submissions.extend(accepted)

        offset += LIMIT
        print(f"Fetched {len(all_submissions)} submissions...")

    return all_submissions

def fetch_submission_code(submission_id):
    response = requests.post(
        GRAPHQL_URL,
        json={
            "query": SUBMISSION_DETAIL_QUERY,
            "variables": {"id": int(submission_id)}
        },
        headers=HEADERS
    )

    if response.status_code != 200:
        print("❌ GraphQL HTTP error:", response.text)
        return None

    data = response.json()

    if "data" not in data:
        print("⚠️ Unexpected response:", data)
        return None

    # Handle both possible keys
    detail = None

    if "submissionDetails" in data["data"]:
        detail = data["data"]["submissionDetails"]
    elif "submissionDetail" in data["data"]:
        detail = data["data"]["submissionDetail"]

    if detail is None:
        print(f"⚠️ No details found for submission {submission_id}")
        return None

    return detail.get("code")

def fetch_difficulty(slug):
    response = requests.post(
        GRAPHQL_URL,
        json={
            "query": DIFFICULTY_QUERY,
            "variables": {"titleSlug": slug}
        },
        headers=HEADERS
    )

    if response.status_code != 200:
        return "Unknown"

    data = response.json()

    try:
        return data["data"]["question"]["difficulty"]
    except:
        return "Unknown"

def keep_latest_per_language(submissions):
    submissions.sort(key=lambda x: int(x['timestamp']), reverse=True)

    seen = set()
    filtered = []

    for sub in submissions:
        key = f"{sub['titleSlug']}_{sub['lang']}"
        if key not in seen:
            seen.add(key)
            filtered.append(sub)

    print(f"Filtered to {len(filtered)} unique language submissions.")
    return filtered

def generate_readme(problem_path, title, difficulty, lang):
    readme_path = os.path.join(problem_path, "README.md")

    if os.path.exists(readme_path):
        return # Don't overwrite existing README
    
    content = f"""# {title}

## Difficulty: 
{difficulty}

## Language:
{lang}

## Notes:
- Add any notes or explanations about your solution here.
"""
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(content)


def group_and_save(submissions):
    version_tracker = {}

    for sub in submissions:
        slug = sub["titleSlug"]
        lang = sub["lang"]
        problem_folder = format_problem_folder(slug)

        key = f"{slug}_{lang}"
        version_tracker[key] = version_tracker.get(key, 0) + 1
        version = version_tracker[key]

        difficulty = fetch_difficulty(slug)

        folder_path = os.path.join(
            BASE_DIR,
            difficulty.lower(),
            problem_folder,
            f"version_{version}_{lang.lower()}"
        )

        create_folder(folder_path)
        generate_readme(folder_path, slug, difficulty, lang)

        code = fetch_submission_code(sub["id"])

        if not code:
            print(f"Skipping submission {sub['id']} (no code returned)")
            continue

        ext = get_file_extension(lang)

        file_path = os.path.join(folder_path, f"solution.{ext}")

        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                if f.read() == code:
                    print("Duplicate solution, skipping...")
                    continue

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code)

        print(f"Saved: {file_path}")
        time.sleep(0.4) # To avoid hitting rate limits

if __name__ == "__main__":
    create_folder(BASE_DIR)
    submissions = fetch_all_submissions()
    submissions = keep_latest_per_language(submissions)
    group_and_save(submissions)
    print("✅ Sync complete!")
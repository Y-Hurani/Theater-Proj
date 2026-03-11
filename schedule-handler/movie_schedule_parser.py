import openpyxl
from datetime import datetime, date
from collections import defaultdict
from difflib import SequenceMatcher
from google.oauth2.service_account import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

def upload_to_google_sheet(schedule_dict, dates, spreadsheet_id, sheet_gid=0):
    """
    Upload the formatted schedule to a Google Sheet.
    
    Args:
        schedule_dict: The parsed schedule dictionary
        dates: List of dates
        spreadsheet_id: Your Google Sheet ID (from the URL)
        sheet_gid: Sheet's numeric ID (0 for first sheet, find in URL after #gid=)
    """
    CREDENTIALS_FILE = 'cinema-486500-1660b7757456.json'  # Update this path
    
    credentials = Credentials.from_service_account_file(
        CREDENTIALS_FILE,
        scopes=['https://www.googleapis.com/auth/spreadsheets']
    )
    
    service = build('sheets', 'v4', credentials=credentials)
    
    output = format_output(schedule_dict, dates)
    lines = output.split('\n')
    
    data = [line.split(', ') for line in lines]
    
    # Write using gid instead of sheet name
    service.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=f"Sheet1!A1",  # Use default sheet name
        valueInputOption="RAW",
        body={"values": data}
    ).execute()
    
    print(f"✓ Successfully uploaded to Google Sheet: {spreadsheet_id}")

def string_similarity(a, b):
    """
    Calculate similarity between two strings (0.0 to 1.0).
    Uses SequenceMatcher ratio which is similar to Levenshtein distance.
    """
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def cluster_similar_names(names, similarity_threshold=0.8):
    """
    Cluster similar names together (for handling typos).
    
    Args:
        names: List of movie names
        similarity_threshold: Minimum similarity ratio to group names
                             0.8 = allows up to ~4 character differences
                             0.85 = allows up to ~1-2 character differences
    
    Returns:
        Dictionary mapping canonical name -> list of variant names found
    """
    if not names:
        return {}
    
    # Sort by frequency (most common first) to use as canonical name
    name_counts = defaultdict(int)
    for name in names:
        name_counts[name] += 1
    
    sorted_names = sorted(name_counts.keys(), key=lambda x: name_counts[x], reverse=True)
    
    clusters = {}  # canonical_name -> [variants]
    used = set()
    
    for name in sorted_names:
        if name in used:
            continue
        
        # This is a canonical name
        variants = [name]
        used.add(name)
        
        # Find all similar names
        for other_name in sorted_names:
            if other_name in used:
                continue
            
            similarity = string_similarity(name, other_name)
            if similarity >= similarity_threshold:
                variants.append(other_name)
                used.add(other_name)
        
        clusters[name] = variants
    
    return clusters


def parse_movie_schedule(excel_file, similarity_threshold=0.8):
    """
    Parse messy cinema schedule Excel file and return consolidated movie schedule.
    Automatically clusters similar movie names (handles typos up to ~4 character differences).
    
    Structure:
    Row 3: Dates (datetime objects) at columns 2, 5, 8, 11, 14, 17, 20
    Row 4: "Time", "#1", "#2" headers repeating
    Rows 5+: time, movie1, movie2, time, movie1, movie2, etc.
    
    Times are at columns 1, 4, 7, 10, 13, 16, 19
    Movies are at columns 2-3, 5-6, 8-9, 11-12, 14-15, 17-18, 20-21
    
    Args:
        excel_file: Path to Excel file
        similarity_threshold: Minimum similarity (0.8 allows up to ~4 char differences, 0.85 allows ~1-2)
    """
    
    wb = openpyxl.load_workbook(excel_file)
    ws = wb.active
    
    # Convert to list for easier manipulation
    data = list(ws.iter_rows(values_only=True))
    
    # Find the row with dates (row index ~3, contains datetime objects)
    date_row_idx = None
    for i, row in enumerate(data):
        if row and any(isinstance(cell, datetime) for cell in row if cell is not None):
            date_row_idx = i
            break
    
    if date_row_idx is None:
        raise ValueError("Could not find date row in spreadsheet")
    
    # Extract dates and build column mappings
    dates = []
    time_cols = []
    movie_cols = []  # pairs of (movie1_col, movie2_col) for each day
    
    for col_idx, cell in enumerate(data[date_row_idx]):
        if isinstance(cell, datetime):
            dates.append(cell.date())
            # For this day, time is at col_idx-1, movies at col_idx and col_idx+1
            time_cols.append(col_idx - 1)
            movie_cols.append((col_idx, col_idx + 1))
    
    print(f"Found {len(dates)} days: {dates}")
    print(f"Time columns at: {time_cols}")
    
    # Extract schedule (raw, before clustering)
    schedule_dict = defaultdict(lambda: defaultdict(list))
    
    # Skip header rows and process data
    header_row_idx = date_row_idx + 1
    
    for row_idx in range(header_row_idx + 1, len(data)):
        row = data[row_idx]
        
        # For each day
        for day_idx, (time_col, (movie_col1, movie_col2)) in enumerate(zip(time_cols, movie_cols)):
            # Get time
            if time_col < len(row):
                time_cell = row[time_col]
                if time_cell and hasattr(time_cell, 'hour'):
                    time_str = f"{time_cell.hour}:{str(time_cell.minute).zfill(2)}"
                    
                    # Get movies
                    for movie_col in [movie_col1, movie_col2]:
                        if movie_col < len(row):
                            movie_name = row[movie_col]
                            if movie_name and isinstance(movie_name, str) and movie_name.strip():
                                schedule_dict[movie_name][day_idx].append(time_str)
    
    # Cluster similar names (typo handling)
    all_movie_names = list(schedule_dict.keys())
    print(f"\nRaw movie names found: {all_movie_names}")
    
    name_clusters = cluster_similar_names(all_movie_names, similarity_threshold)
    print(f"\nMovie name clusters (typo correction):")
    for canonical, variants in name_clusters.items():
        if len(variants) > 1:
            print(f"  '{canonical}' <- {variants}")
    
    # Merge clustered names
    consolidated_schedule = defaultdict(lambda: defaultdict(list))
    
    for canonical_name, variant_names in name_clusters.items():
        for variant in variant_names:
            if variant in schedule_dict:
                for day_idx, times in schedule_dict[variant].items():
                    consolidated_schedule[canonical_name][day_idx].extend(times)
    
    return dict(consolidated_schedule), dates


def format_output(schedule_dict, dates):
    """
    Format the schedule dictionary into the desired CSV-like output.
    
    Output format:
    movie_name, day1, day2, day3, ...
    movie1, 12:00 & 4:45 & 8:30, ...
    """
    
    sorted_movies = sorted(schedule_dict.keys())
    
    lines = []
    
    # Header
    header_parts = ["movie_name"]
    for i, d in enumerate(dates):
        header_parts.append(f"day{i+1} ({d.strftime('%m/%d')})")
    lines.append(", ".join(header_parts))
    
    # Data rows
    for movie in sorted_movies:
        row = [movie]
        for day_idx in range(len(dates)):
            times = schedule_dict[movie].get(day_idx, [])
            
            # Convert 12-hour time to sortable format
            def time_to_minutes(time_str):
                """Convert 'HH:MM' (12-hour format) to minutes since 12 PM"""
                h, m = map(int, time_str.split(':'))
                # Convert to 24-hour: 12:xx stays 0:xx, 1:xx stays 1:xx, etc.
                if h == 12:
                    h = 0
                return h * 60 + m
            
            # Sort chronologically (12:00 PM first)
            times_sorted = sorted(set(times), key=time_to_minutes)
            time_str = " & ".join(times_sorted)
            row.append(time_str)
        lines.append(", ".join(row))
    
    return "\n".join(lines)


if __name__ == "__main__":
    excel_file = 'schedule.xlsx'
    GOOGLE_SHEET_ID = '1dU0FJWhuHddMF9d4xi_ojnCFN8VzA4u12I-O90Mn0X8'
    
    print("Parsing movie schedule...")
    schedule, dates = parse_movie_schedule(excel_file, similarity_threshold=0.8)
    
    print("\nUploading to Google Sheet...")
    upload_to_google_sheet(schedule, dates, GOOGLE_SHEET_ID)
    
    print("Done!")
#```

## Finding Your Sheet ID

# The Sheet ID is in your Google Sheet URL:
#```
# https://docs.google.com/spreadsheets/d/[SHEET_ID]/edit#gid=0
#                                         ^^^^^^^^

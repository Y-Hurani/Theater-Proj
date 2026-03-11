from Movie import *
from Showtime import *
from Schedule import *

showing_per_movie = 2


def time_to_slot(self, hour, minute=0):
    """Convert actual time to half-hour slot index."""
    return int((hour - self.start_time) * 2 + minute / 30)

def slot_to_time(self, slot_index):
    """Convert slot index back to human-readable time."""
    hour = self.start_time + slot_index // 2
    minute = 30 * (slot_index % 2)
    return f"{int(hour)}:{minute:02d}"

def arabic_coverage_score(schedule):
    """
    Calculate the percentage of time slots after 3pm that have Arabic movie coverage.
    Returns a float between 0.0 and 1.0 (or as percentage if multiplied by 100).
    
    3pm corresponds to slot index 6 (assuming start_time=12: 12->0, 12:30->1, ... 3pm->6)
    """
    # Precompute Arabic movie coverage per theater
    arabic_coverage = [
        [False] * schedule.slots_per_day for _ in range(schedule.n_theaters)
    ]

    # Mark coverage intervals for each Arabic movie
    for t in range(schedule.n_theaters):
        for start in range(schedule.slots_per_day):
            movie = schedule.grid[t][start]
            if movie and movie.is_arabic:
                # Mark all time slots this Arabic movie occupies
                for s in range(start, min(start + movie.duration, schedule.slots_per_day)):
                    arabic_coverage[t][s] = True

    # Count slots after 3pm (slot 6 onwards) that have coverage
    slots_to_check = list(range(6, schedule.slots_per_day - 3))
    
    if not slots_to_check:
        return 1.0  # No slots to check, consider as 100% covered
    
    covered_slots = sum(
        1 for slot in slots_to_check 
        if any(arabic_coverage[t][slot] for t in range(schedule.n_theaters))
    )
    
    total_slots = len(slots_to_check)
    return covered_slots / total_slots if total_slots > 0 else 1.0

def last_start_times(schedule, movie):
        """
        Return a list of all start slots for the given movie across all theaters.
        """
        starts = []
        for t in range(schedule.n_theaters):
            for i, m in enumerate(schedule.grid[t]):
                if m == movie:
                    # Only count the first slot of this movie occurrence
                    if i == 0 or schedule.grid[t][i-1] != movie:
                        starts.append(i)
        return starts

def checkIfValid(schedule, movie, theater, start_slot):
    # Prevent exceeding allowed showings
    # max_showings = showing_per_movie
    #if schedule.count_showings(movie) > max_showings:
    #    return False

    # 2. Overlaps (only check start slot)
    if schedule.overlaps(theater, start_slot, movie):
        #print(1.5)
        return False
    
    #if movie.is_arabic and 4 > start_slot:
    #    return False
    # 2. 3-hour gap (6 half-hour slots) between any two showings of the same movie
    for last_start in last_start_times(schedule, movie):
        if abs(start_slot - last_start) < 5:
            #print(2)
            return False

    # 3. Kids movie timing (slots 8..15 = 16:30)
    if (movie.is_kids or movie.custom_flag) and not (8 <= start_slot < 17):
        #print(3)
        return False
    
    # 4. "Good" movie after 5pm (slot >= 10)
    if movie.is_good and not (8 <= start_slot):
        #print(4)
        return False
    
    if movie.is_horror and start_slot < 10:
        return False
    
    # 5. Latest allowed start
    if start_slot > schedule.latest_start_slot:
        #print(5)
        return False

    return True

def prepare_movie_order(movies, schedule):
    """
    Compute how constrained each movie is and sort them accordingly.
    """
    for movie in movies:
        # Determine valid start times for this movie
        if movie.is_kids:
            # Kids movies can start only between 7 and 16 (inclusive)
            possible_starts = list(range(7, 17))
        else:
            # All other movies can start in any slot that fits in the day
            possible_starts = list(
                range(schedule.slots_per_day - movie.duration + 1)
            )

        # Count how many total valid positions (theater x start) could work
        valid_slots = 0
        for theater in range(schedule.n_theaters):
            for start in possible_starts:
                if checkIfValid(schedule, movie, theater, start):
                    valid_slots += 1

        # Base constraint = fewer valid slots → higher difficulty
        # Longer movies → higher difficulty
        # Kids/Arabic → extra priority since they require 2 showings
        constraint_score = (
            (schedule.n_theaters * schedule.slots_per_day - valid_slots)
            + movie.duration
            + (0 if (movie.is_arabic) else 0)
        )

        movie.constraint_score = constraint_score

    # Sort by descending constraint score (most constrained first)
    movies.sort(key=lambda m: m.constraint_score, reverse=True)

def get_schedule_signature(schedule):
    """Return a hashable representation of a schedule’s movie placements."""
    sig = {}
    for movie in movies:
        starts = last_start_times(schedule, movie)
        if starts:
            sig[movie.title] = tuple(sorted(starts))
    # Sort dictionary into a tuple for reliable hashing
    return tuple(sorted(sig.items()))

def is_substantially_different(schedule, found_schedules, threshold=1.0):
    """
    Return True if this schedule differs from all previously found ones
    by at least `threshold` fraction of movies (based on their start times).
    threshold=1.0 → all movies differ
    """
    new_sig = {m.title: tuple(sorted(last_start_times(schedule, m))) for m in movies}

    for prev in found_schedules:
        prev_sig = {m.title: tuple(sorted(last_start_times(prev, m))) for m in prev.all_movies}
        differing = sum(1 for title in new_sig if new_sig[title] != prev_sig.get(title, None))
        if differing / len(new_sig) < threshold:
            # Too similar → reject
            return False

    return True

def try_schedule(schedule, movies, index=0, depth=0, find_n=None, found=None, is_top=False, target_backtrack=3):
    if found is None:
        found = []

    if index == len(movies):
        if schedule.valid_counts(showing_per_movie):
            if is_substantially_different(schedule, found, threshold=0.8):
                coverage_pct = arabic_coverage_score(schedule) * 100
                found.append(schedule.copy())

                print(f"✅ Found {len(found)} substantially different schedule(s)! Arabic coverage after 3pm: {coverage_pct:.1f}%")
                print_schedule_by_movie(schedule)
                print_schedule(schedule)

            # Signal to backtrack to target_backtrack index
            return False, found, target_backtrack
        return False, found, None

    movie = movies[index]
    range_start = 2 if movie.is_arabic else 1
    range_start = 1
    custom_showing = 1 if movie.custom_flag else showing_per_movie

    for n_showings in range(custom_showing, range_start - 1, -1):
        should_stop, found, backtrack_to = try_place_showings(
            schedule, movies, movie, n_showings, index, depth, find_n, found, target_backtrack
        )

        if should_stop:
            return True, found, None

        # If we received a backtrack signal
        if backtrack_to is not None:
            if index > backtrack_to:
                # Propagate upward
                return False, found, backtrack_to
            elif index == backtrack_to:
                # We're at the target level, consume the signal and continue
                continue
            # else: index < backtrack_to shouldn't happen

    return False, found, None

def try_place_showings(schedule, movies, movie, remaining, index, depth,
                       find_n, found, target_backtrack, placed=None):
    if placed is None:
        placed = []

    if remaining == 0:
        should_stop, found, backtrack_to = try_schedule(
            schedule, movies, index + 1, depth + 1, find_n, found, target_backtrack=target_backtrack
        )
        
        # Propagate backtrack signal if we're not at the target
        if backtrack_to is not None and index > backtrack_to:
            return False, found, backtrack_to
        
        # If we're at the target or below, consume it
        if backtrack_to is not None and index <= backtrack_to:
            return False, found, None
            
        return should_stop, found, None

    for theater in range(schedule.n_theaters):
        for start in range(schedule.slots_per_day):
            if checkIfValid(schedule, movie, theater, start):
                schedule.place_movie(movie, theater, start)
                placed.append((theater, start))

                blocked = False
                for mv in movies[index+1:]:
                    if not has_any_valid_placement(schedule, mv):
                        blocked = True
                        break

                if blocked:
                    schedule.remove_movie(movie, theater, start)
                    placed.pop()
                    continue

                should_stop, found, backtrack_to = try_place_showings(
                    schedule, movies, movie, remaining - 1, index, depth,
                    find_n, found, target_backtrack, placed
                )

                schedule.remove_movie(movie, theater, start)
                placed.pop()

                if should_stop:
                    return True, found, None
                
                # Propagate backtrack signal if we're not at the target
                if backtrack_to is not None and index > backtrack_to:
                    return False, found, backtrack_to

    return False, found, None

def find_multiple_schedules(movies, n_theaters, start_time, end_time, is_weekend, find_n=3, backtrack_to_index=3):
    schedule = Schedule(movies, n_theaters, start_time, end_time, is_weekend)
    prepare_movie_order(movies, schedule)

    _, found_schedules, _ = try_schedule(
        schedule, movies, index=0, depth=0, find_n=find_n,
        found=[], is_top=True, target_backtrack=backtrack_to_index
    )
    
    return found_schedules

def print_schedule(schedule):
    for t, row in enumerate(schedule.grid):
        print(f"Theater {t+1}: ", end="")
        for slot, movie in enumerate(row):
            if movie:
                print(movie.title[0], end="")  # first letter
            else:
                print(".", end="")
        print()

def print_schedule_by_movie(s):
    """Print schedule as Movie Title: Time & Time ... handling duplicates and 24h wrap."""
    #seen = set()  # to avoid printing duplicates 
    seen = set()
    #print(s)
    total = 0
    for movie in s.all_movies:
        if movie.title in seen:
            continue
        seen.add(movie.title)

        starts = last_start_times(s, movie)
            
        if not starts:
            continue  # skip movies not scheduled

        times = []
        for start in sorted(starts):
            # start time
            pmam = 'am'
            hour = int(s.start_time + start // 2)
            minute = 30 * (start % 2)
            if hour > 12:
                hour -= 12
                pmam = "pm"
                    

            # end time
            #end_slot = start + int(movie.duration)
            #end_hour = int(s.start_time + end_slot // 2)
            #end_minute = 30 * (end_slot % 2)
            #if end_hour >= 24:
            #    end_hour -= 24
            #    pmam = 'am'

            times.append(f"{hour}:{minute:02d}{pmam}")# - {end_hour}:{end_minute:02d}{pmam}")
            total += 1
        print(f"{movie.title}: {' & '.join(times)}")
    print(total)

def has_any_valid_placement(schedule, movie):
    """Fast forward-checking: ensure at least one legal slot remains."""
    for t in range(schedule.n_theaters):
        for start in range(schedule.slots_per_day):
            if schedule.is_free(t, start) and not schedule.overlaps(t, start, movie):
                if checkIfValid(schedule, movie, t, start):
                    return True
    return False


if __name__ == "__main__":
    # Step 1: generate test CSV
    generate_test_csv()

    # Step 2: read movies
    movies = read_movies_from_csv()

    # Step 2b: expand movies to at most 2 per movie
    n_theaters = 2
    start_time = 12
    end_time = 23.5
    is_weekend = True
    slots_per_day = int((end_time - start_time) * 2)
    #movies = expand_movies_for_schedule(movies, n_theaters, slots_per_day, showing_per_movie)
    #movies.pop(15)
    #movies.pop(7)
    #movies.pop(0)
    a = []
    # Step 3: create weekday schedule
    
    schedule = Schedule(movies, n_theaters=n_theaters, start_time=start_time, end_time=end_time, is_weekend=is_weekend)
    prepare_movie_order(movies, schedule)
    schedule.all_movies = movies
    for movie in movies:
        a.append(movie.title)
    print(a)
    dummyMovie = Movie(
                    title="dummy",
                    duration_hours=float(1),
                    is_kids=False,
                    is_arabic=False,
                    is_good=False,
                    is_horror=False,
                    custom_flag=False
                )
    schedule_test = schedule.copy()

    total_slots_needed = sum(m.duration for m in movies)
    total_slots_available = schedule.n_theaters * schedule.slots_per_day
    print(total_slots_needed, total_slots_available)

    # Step 4: attempt to schedule
    found = find_multiple_schedules(movies, n_theaters, start_time, end_time, 
                                is_weekend, find_n=3, backtrack_to_index=2)

    if found:
        print("\n🎥 FINAL SCHEDULES:\n")
        print_schedule_by_movie(found[0])
    else:
        print("❌ No valid schedule found.")
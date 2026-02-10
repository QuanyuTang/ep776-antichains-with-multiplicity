from itertools import combinations

n = 8
U = (1 << n) - 1

def popcount(x): 
    return x.bit_count()

def comp(x): 
    return U ^ x

def intersects(a, b): 
    return (a & b) != 0

def subset(a, b): 
    return (a & ~b) == 0

# all subsets by size as bitmasks
subs_by_size = {k: [] for k in range(n+1)}
for x in range(1 << n):
    subs_by_size[popcount(x)].append(x)

edges  = subs_by_size[2]
triples= subs_by_size[3]
quads  = subs_by_size[4]

def search():
    # choose exactly 3 sets in each level 2..6
    for E in combinations(edges, 3):              # level 2
        E = set(E)

        # candidates for complements of level-6 sets (also edges),
        # must intersect every edge in E (else a level-2 set would be contained in a level-6 set)
        M_candidates = [m for m in edges if all(intersects(m, e) for e in E)]
        for M in combinations(M_candidates, 3):   # M = complements of level-6 sets
            M = set(M)

            # level 3: must not contain any edge in E, and must intersect every m in M
            T_candidates = []
            for t in triples:
                if all(not subset(e, t) for e in E) and all(intersects(t, m) for m in M):
                    T_candidates.append(t)
            for T in combinations(T_candidates, 3):
                T = set(T)

                # level 5 encoded by complements N (triples):
                # - any edge in E must intersect each n in N (else edge ⊂ 5-set)
                # - any triple in T must intersect each n in N (else triple ⊂ 5-set)
                # - also no m in M may be subset of n (else 5-set ⊂ 6-set)
                N_candidates = []
                for ntr in triples:
                    ok1 = all(intersects(ntr, e) for e in E)
                    ok2 = all(intersects(ntr, t) for t in T)
                    ok3 = all(not subset(m, ntr) for m in M)
                    if ok1 and ok2 and ok3:
                        N_candidates.append(ntr)
                for N in combinations(N_candidates, 3):
                    N = set(N)

                    # level 4:
                    # - cannot contain any edge in E
                    # - cannot contain any triple in T
                    # - must intersect every m in M (else quad ⊂ 6-set)
                    # - must intersect every n in N (else quad ⊂ 5-set)
                    Q_candidates = []
                    for q in quads:
                        if any(subset(e, q) for e in E): 
                            continue
                        if any(subset(t, q) for t in T): 
                            continue
                        if any(not intersects(q, m) for m in M): 
                            continue
                        if any(not intersects(q, ntr) for ntr in N): 
                            continue
                        Q_candidates.append(q)

                    for Q in combinations(Q_candidates, 3):
                        # found a full structure -> existence
                        return (E, T, Q, N, M)

    return None

print(search())
def quick_sort(values, key=lambda value: value):
    ordered = []
    pending = [(list(values), True)]
    while pending:
        group, needs_partition = pending.pop()
        if not needs_partition or len(group) < 2:
            ordered.extend(group)
            continue

        pivot_key = key(group[len(group) // 2])
        smaller, equal, larger = [], [], []
        for value in group:
            value_key = key(value)
            if value_key < pivot_key:
                smaller.append(value)
            elif value_key > pivot_key:
                larger.append(value)
            else:
                equal.append(value)

        # Push the right partition first so the left is popped first. / 先压入右分区，使左分区先出栈。
        pending.extend([(larger, True), (equal, False), (smaller, True)])
    return ordered

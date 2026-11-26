L = input().split()
result = []
neg_count = []
for i in L:
    if int(i) > 0:
        result.append(int(i))
    elif int(i) <= 0:
        neg_count.append(int(i))
result.extend(neg_count)
print(result)




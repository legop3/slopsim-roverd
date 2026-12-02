"""Grid A* for local dock approach; collision clearance includes rover radius."""
import math,heapq
def plan(start,goal,obstacles,step=.25):
    def cell(v): return tuple(round(x/step) for x in v)
    a,b=cell(start),cell(goal)
    blocked=set()
    for x,y,w,d,yaw in obstacles:
        c,s=math.cos(yaw),math.sin(yaw)
        reach=math.hypot(w,d)/2+.25
        for i in range(math.floor((x-reach)/step),math.ceil((x+reach)/step)+1):
            for j in range(math.floor((y-reach)/step),math.ceil((y+reach)/step)+1):
                dx,dy=i*step-x,j*step-y
                if abs(c*dx+s*dy)<w/2+.22 and abs(-s*dx+c*dy)<d/2+.22: blocked.add((i,j))
    blocked.discard(a); blocked.discard(b)
    queue=[(0,0,a)]; cost={a:0}; prev={}
    while queue and len(cost)<20000:
        _,g,u=heapq.heappop(queue)
        if g!=cost[u]: continue
        if u==b:
            out=[]
            while u!=a: out.append((u[0]*step,u[1]*step));u=prev[u]
            return out[::-1]+[goal]
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            v=(u[0]+dx,u[1]+dy)
            if max(abs(v[0]),abs(v[1]))>76 or v in blocked: continue
            if dx and dy and ((u[0]+dx,u[1]) in blocked or (u[0],u[1]+dy) in blocked): continue
            ng=g+math.hypot(dx,dy)
            if ng<cost.get(v,float("inf")):
                cost[v]=ng;prev[v]=u;heapq.heappush(queue,(ng+math.dist(v,b),ng,v))
    return []

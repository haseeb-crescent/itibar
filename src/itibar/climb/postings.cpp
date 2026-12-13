// Input rows sorted by numeric version ID, items in Python lexical order.
// Keep the intersection sum in that same order to reproduce the frozen score.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>
using namespace std;
struct Doc { int length; double weight=0; vector<int> items; };
struct Edge { int a,b; double score; };
template<class T> void load(T& x) { if(fread(&x,sizeof(x),1,stdin)!=1) abort(); }
int main() {
    int n,m; load(n); load(m);
    vector<double> weights(m);
    vector<vector<int>> postings(m);
    vector<int> eligible(m);
    for(int i=0;i<m;i++){ load(weights[i]); load(eligible[i]); }
    vector<Doc> docs(n);
    vector<int> last(n,-1);
    vector<Edge> edges;
    FILE* out=fopen("edges.bin","wb");
    for(int i=0;i<n;i++){
        auto& d=docs[i];
        int k; load(d.length); load(k); d.items.resize(k);
        for(int& t:d.items){load(t); d.weight+=weights[t];}
        int exact; load(exact);
        auto visit=[&](int t){
            if(!eligible[t])return;
            for(int j:postings[t]){
                if(last[j]==i) continue;
                last[j]=i;
                auto& e=docs[j];
                double inter=0;
                auto a=d.items.begin(), b=e.items.begin();
                while(a!=d.items.end() && b!=e.items.end()){
                    if(*a<*b) ++a;
                    else if(*b<*a) ++b;
                    else { inter+=weights[*a]; ++a; ++b; }
                }
                double l=min(d.length,e.length);
                double s=max(2*inter/(d.weight+e.weight), inter/min(d.weight,e.weight)*l/(l+4));
                Edge edge{j,i,s};
                if(fwrite(&edge,sizeof(edge),1,out)!=1)abort();
                if(s>=.05)edges.push_back(edge);
            }
            postings[t].push_back(i);
        };
        for(int t:d.items)visit(t);
        visit(exact);
    }
    if(fclose(out))abort();
    // A merge becomes possible at the last cross-edge, never before.
    sort(edges.begin(),edges.end(),[](auto x,auto y){
        if(x.score!=y.score)return x.score>y.score;
        return x.a==y.a?x.b<y.b:x.a<y.a;
    });
    vector<vector<int>> groups(n);
    vector<int> root(n);
    vector<vector<pair<int,double>>> adj(n);
    for(int i=0;i<n;i++){groups[i]={i};root[i]=i;}
    for(auto e:edges){adj[e.a].push_back({e.b,e.score});adj[e.b].push_back({e.a,e.score});}
    for(auto& v:adj)sort(v.begin(),v.end());
    FILE* tree=fopen("merges.bin","wb");
    for(auto e:edges){
        int x=root[e.a],y=root[e.b];
        if(x==y)continue;
        if(x>y)swap(x,y);
        bool ok=true;
        for(int a:groups[x]){
            for(int b:groups[y]){
                auto it=lower_bound(adj[a].begin(),adj[a].end(),make_pair(b,e.score));
                if(it==adj[a].end() || it->first!=b){ok=false;break;}
            }
            if(!ok)break;
        }
        if(ok){
            Edge link{x,y,e.score};
            if(fwrite(&link,sizeof(link),1,tree)!=1)abort();
            for(int a:groups[y]){root[a]=x;groups[x].push_back(a);}
            groups[y].clear();
        }
    }
    return fclose(tree);
}

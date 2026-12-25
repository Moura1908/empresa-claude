from rodar import resultados
B=lambda c,**k:{"ferramenta":"Bash","entrada":{"command":c,"description":"d",**k}}
def show(t,ev,n=260): 
    print("==",t); [print("  ",x[0],"| erro" if x[2] else "| ok","|",str(x[1])[:110],"\n        ->",x[3][:n].replace("\n"," ⏎ ")) for x in resultados(ev)]

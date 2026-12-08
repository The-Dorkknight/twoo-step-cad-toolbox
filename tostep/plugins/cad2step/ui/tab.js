hookDrop('cad','.igs,.iges,.brep,.brp,.stpz,.gz,.p21,.stp,.step');
function runCad(){start('cad','cad',{make_solid:$('cad-solid').checked,repair:$('cad-repair').checked,sew_tolerance:$('cad-tol').value})}
bpMount('cad','convert');

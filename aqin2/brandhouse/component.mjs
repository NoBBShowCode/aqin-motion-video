// Bound into the project as a hashed Layer B component by reuse.pin.
let instance;
export function mount(container) {
  container.style.overflow='hidden';
  instance=null;
  target=container;
}
let target;
export function renderAt(frame,props) {
  if(!instance)instance=createPerformance(target,units[0],props);
  instance.render(Math.floor(frame+1e-6));
}
export function getSemanticBounds() {
  return instance.bounds();
}

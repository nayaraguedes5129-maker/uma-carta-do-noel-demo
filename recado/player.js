const video = document.querySelector('video');
const watchButton = document.querySelector('.watch');

video.controls = false;
watchButton.hidden = false;
watchButton.addEventListener('click', async () => {
  watchButton.hidden = true;
  video.controls = true;
  video.focus();
  try {
    await video.play();
  } catch {
    video.controls = false;
    watchButton.hidden = false;
    watchButton.focus();
  }
});

const stars = document.querySelector('.stars');
for (let index = 0; index < 65; index += 1) {
  const star = document.createElement('span');
  star.className = 'star';
  star.style.left = `${2 + Math.random() * 96}%`;
  star.style.top = `${3 + Math.random() * 94}%`;
  star.style.setProperty('--size', `${3 + Math.random() * 6}px`);
  star.style.setProperty('--duration', `${5 + Math.random() * 5}s`);
  star.style.setProperty('--delay', `${-Math.random() * 10}s`);
  stars.append(star);
}

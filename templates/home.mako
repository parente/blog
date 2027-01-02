## -*- coding: utf-8 -*-
<%inherit file="shell.mako"/>
<%block name="header">
  <title>${site_name}</title>
  <meta name="description" content="${page['excerpt']|h}" />
  <meta name="author" content="${page['author']}" />
</%block>

<%block name="mainColumn">
  % if 'intro' in page:
    <p class="homeIntro">${page['intro']}</p>
  % endif

  <section class="homeSection">
    <div class="sectionHeader">
      <h2 class="pageTitle">Lately</h2>
      % if 'lately_lead' in page:
        <span class="sectionAside">${page['lately_lead']}</span>
      % endif
    </div>
    <div class="tinkeringList">
      ${page['html']}
      <p class="sectionMore"><a rel="me" href="https://github.com/parente">More on GitHub &#187;</a></p>
    </div>
  </section>

  <section class="homeSection">
    <div class="sectionHeader">
      <h2 class="pageTitle">Blog</h2>
      % if 'blog_lead' in page:
        <span class="sectionAside">${page['blog_lead']}</span>
      % endif
    </div>
    <ul class="archiveList">
    % for recent in recent_posts:
      <li><span class="date">${recent['date'].strftime('%Y-%m-%d')}</span> &mdash; <a href="${site_root}/${recent['slug']}/">${recent['title']}</a></li>
    % endfor
      <li class="sectionMore"><a href="${site_root}/posts/">See all posts &#187;</a></li>
    </ul>
  </section>
</%block>
